"""arq background worker for embedding computation and AI tasks.

Runs via: arq app.worker.WorkerSettings

Lifecycle:
  startup  — creates async DB engine, Redis client, Milvus connection
  shutdown — disposes engine, closes Redis
"""

import json
import time
from datetime import datetime, timezone
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.metrics import task_processing_duration
from app.models.recipe import Recipe
from app.vector.embeddings import embed, format_recipe_for_embedding
from app.vector.milvus_client import upsert_embedding

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def publish_event(
    redis, user_id: str, event: str, payload: dict
) -> None:
    """Publish event to Redis Pub/Sub for WebSocket fan-out."""
    channel = f"channel:user:{user_id}"
    message = json.dumps(
        {
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
    )
    await redis.publish(channel, message)


# ---------------------------------------------------------------------------
# Task: compute_embedding (fully implemented)
# ---------------------------------------------------------------------------


async def compute_embedding(ctx: dict, *, recipe_id: str) -> None:
    """Compute and store a 768-dim RecipeBERT embedding for a recipe.

    Steps:
      1. Load recipe from DB
      2. Set embedding_status = 'processing'
      3. Format recipe text and call the embedding service
      4. Upsert vector into Milvus
      5. Set embedding_status = 'complete' (or 'failed' on error)
    """
    start = time.time()
    db_session: async_sessionmaker[AsyncSession] = ctx["db_session"]
    recipe_uuid = UUID(recipe_id)

    logger.info("compute_embedding_start", recipe_id=recipe_id)

    async with db_session() as db:
        stmt = select(Recipe).where(
            Recipe.id == recipe_uuid,
            Recipe.deleted_at.is_(None),
        )

        try:
            recipe = (await db.execute(stmt)).scalar_one_or_none()
            if not recipe:
                logger.warning(
                    "compute_embedding_recipe_not_found",
                    recipe_id=recipe_id,
                )
                return

            # Mark as processing
            recipe.embedding_status = "processing"
            await db.commit()

            # Build text and compute embedding
            text = format_recipe_for_embedding(recipe)
            vector = await embed(text)

            # Store in Milvus
            success = await upsert_embedding(
                recipe_uuid, vector, recipe.cuisine_type
            )
            if not success:
                raise RuntimeError("Milvus upsert returned False")

            # Mark as complete
            recipe.embedding_status = "complete"
            await db.commit()

            duration = time.time() - start
            task_processing_duration.labels(
                task_type="compute_embedding"
            ).observe(duration)
            logger.info(
                "compute_embedding_complete",
                recipe_id=recipe_id,
                duration_ms=round(duration * 1000),
            )

        except Exception as exc:
            duration = time.time() - start
            task_processing_duration.labels(
                task_type="compute_embedding"
            ).observe(duration)
            logger.error(
                "compute_embedding_failed",
                recipe_id=recipe_id,
                error=str(exc),
                duration_ms=round(duration * 1000),
            )
            try:
                await db.rollback()
                recipe = (await db.execute(stmt)).scalar_one_or_none()
                if recipe:
                    recipe.embedding_status = "failed"
                    await db.commit()
            except Exception as inner:
                logger.error(
                    "compute_embedding_status_update_failed",
                    recipe_id=recipe_id,
                    error=str(inner),
                )


# ---------------------------------------------------------------------------
# AI tasks (call real AI service functions)
# ---------------------------------------------------------------------------


async def ai_recipe_generation_task(
    ctx: dict, *, prompt: str, user_id: str
) -> None:
    """Generate a recipe from a natural-language prompt via LLM."""
    start = time.time()
    redis = ctx["redis"]
    db_session = ctx["db_session"]
    logger.info("ai_recipe_generation_task_start", user_id=user_id)

    try:
        from app.services.ai_service import generate_recipe

        result = await generate_recipe(prompt)

        # Create recipe in DB
        async with db_session() as db:
            recipe = Recipe(
                user_id=UUID(user_id),
                name=result.get("name", "AI Generated Recipe"),
                description=result.get("description"),
                ingredients=result.get("ingredients", []),
                instructions=result.get("instructions", []),
                cuisine_type=result.get("cuisine_type"),
                prep_time_minutes=result.get("prep_time_minutes"),
                cook_time_minutes=result.get("cook_time_minutes"),
                servings=result.get("servings"),
                difficulty=result.get("difficulty"),
                is_ai_generated=True,
            )
            db.add(recipe)
            await db.commit()
            await db.refresh(recipe)
            recipe_id = str(recipe.id)

        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": None,
            "result": {**result, "id": recipe_id},
            "error": None,
        })

        # Enqueue embedding computation
        from arq import ArqRedis
        arq_pool = ArqRedis(pool_or_conn=redis.connection_pool)
        try:
            await arq_pool.enqueue_job("compute_embedding", recipe_id=recipe_id)
        except Exception:
            logger.warning("embedding_enqueue_failed", recipe_id=recipe_id)

    except Exception as exc:
        from app.services.ai_service import AIRateLimitError

        if isinstance(exc, AIRateLimitError):
            error_msg = exc.user_message
        else:
            logger.error("ai_recipe_generation_task_failed", user_id=user_id, error=str(exc))
            error_msg = "Something went wrong — please try again."
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": None, "result": None, "error": error_msg,
        })
    finally:
        task_processing_duration.labels(task_type="ai_generation").observe(time.time() - start)


async def ai_parse_task(
    ctx: dict, *, raw_text: str, user_id: str
) -> None:
    """Parse unstructured text into a structured recipe via LLM."""
    start = time.time()
    redis = ctx["redis"]
    db_session = ctx["db_session"]
    logger.info("ai_parse_task_start", user_id=user_id)

    try:
        from app.services.ai_service import parse_recipe_text

        result = await parse_recipe_text(raw_text)

        if result.get("error"):
            await publish_event(redis, user_id, "ai_job_complete", {
                "job_id": None, "result": None, "error": result["error"],
            })
            return

        # Create recipe in DB
        async with db_session() as db:
            recipe = Recipe(
                user_id=UUID(user_id),
                name=result.get("name", "Parsed Recipe"),
                description=result.get("description"),
                ingredients=result.get("ingredients", []),
                instructions=result.get("instructions", []),
                cuisine_type=result.get("cuisine_type"),
                prep_time_minutes=result.get("prep_time_minutes"),
                cook_time_minutes=result.get("cook_time_minutes"),
                servings=result.get("servings"),
                difficulty=result.get("difficulty"),
                is_ai_generated=True,
            )
            db.add(recipe)
            await db.commit()
            await db.refresh(recipe)
            recipe_id = str(recipe.id)

        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": None,
            "result": {**result, "id": recipe_id},
            "error": None,
        })

    except Exception as exc:
        from app.services.ai_service import AIRateLimitError

        if isinstance(exc, AIRateLimitError):
            error_msg = exc.user_message
        else:
            logger.error("ai_parse_task_failed", user_id=user_id, error=str(exc))
            error_msg = "Something went wrong — please try again."
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": None, "result": None, "error": error_msg,
        })
    finally:
        task_processing_duration.labels(task_type="ai_parse").observe(time.time() - start)


async def recipe_qa_task(
    ctx: dict, *, recipe_id: str, question: str, user_id: str
) -> None:
    """Answer a user question grounded in a single recipe (RAG)."""
    start = time.time()
    redis = ctx["redis"]
    db_session = ctx["db_session"]
    logger.info("recipe_qa_task_start", recipe_id=recipe_id, user_id=user_id)

    try:
        from app.services.ai_service import recipe_qa

        async with db_session() as db:
            stmt = select(Recipe).where(
                Recipe.id == UUID(recipe_id),
                Recipe.deleted_at.is_(None),
            )
            recipe = (await db.execute(stmt)).scalar_one_or_none()
            if not recipe:
                await publish_event(redis, user_id, "ai_job_complete", {
                    "job_id": None, "result": None, "error": "Recipe not found",
                })
                return

            qa_result = await recipe_qa(recipe, question)

        # Validate and normalize updates so they match RecipeUpdate schema
        action = qa_result.get("action")
        updates = qa_result.get("updates")
        if action == "update_recipe" and isinstance(updates, dict):
            valid_fields = {
                "name", "description", "ingredients", "instructions",
                "cuisine_type", "prep_time_minutes", "cook_time_minutes",
                "servings", "difficulty",
            }
            # Keep only fields that RecipeUpdate accepts
            clean_updates = {k: v for k, v in updates.items() if k in valid_fields}
            # Coerce ingredient quantities to strings (LLMs often return numbers)
            if "ingredients" in clean_updates and isinstance(clean_updates["ingredients"], list):
                for ing in clean_updates["ingredients"]:
                    if isinstance(ing, dict):
                        if "quantity" in ing:
                            ing["quantity"] = str(ing["quantity"])
                        if "unit" in ing:
                            ing["unit"] = str(ing.get("unit") or "")
            # Coerce instruction steps to int
            if "instructions" in clean_updates and isinstance(clean_updates["instructions"], list):
                for idx, step in enumerate(clean_updates["instructions"]):
                    if isinstance(step, dict):
                        step["step"] = idx + 1  # ensure sequential numbering
            if not clean_updates:
                logger.warning(
                    "qa_updates_empty_after_validation",
                    raw_keys=list(updates.keys()),
                    recipe_id=recipe_id,
                )
                action = None
                clean_updates = None
        else:
            clean_updates = None
            if action == "update_recipe":
                action = None  # action without valid updates

        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": None,
            "result": {
                "answer": qa_result.get("answer", ""),
                "action": action,
                "updates": clean_updates,
                "recipe_id": recipe_id,
            },
            "error": None,
        })

    except Exception as exc:
        from app.services.ai_service import AIRateLimitError

        if isinstance(exc, AIRateLimitError):
            error_msg = exc.user_message
        else:
            logger.error("recipe_qa_task_failed", recipe_id=recipe_id, user_id=user_id, error=str(exc))
            error_msg = "Something went wrong — please try again."
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": None, "result": None, "error": error_msg,
        })
    finally:
        task_processing_duration.labels(task_type="recipe_qa").observe(time.time() - start)


async def ai_image_to_recipe_task(
    ctx: dict, *, job_id: str, user_id: str
) -> None:
    """Extract a structured recipe from an uploaded image via vision LLM."""
    start = time.time()
    redis = ctx["redis"]
    db_session = ctx["db_session"]
    logger.info("ai_image_to_recipe_task_start", job_id=job_id, user_id=user_id)

    try:
        from app.services.ai_service import image_to_recipe

        # Read image from Redis
        image_bytes = await redis.get(f"image_job:{job_id}")
        if not image_bytes:
            await publish_event(redis, user_id, "ai_job_complete", {
                "job_id": job_id, "result": None, "error": "Image expired or not found",
            })
            return

        mime_type = await redis.get(f"image_job:{job_id}:mime") or "image/jpeg"
        if isinstance(mime_type, bytes):
            mime_type = mime_type.decode()

        result = await image_to_recipe(image_bytes, mime_type)

        if result.get("error"):
            await publish_event(redis, user_id, "ai_job_complete", {
                "job_id": job_id, "result": None, "error": result["error"],
            })
            return

        # Create recipe in DB
        async with db_session() as db:
            recipe = Recipe(
                user_id=UUID(user_id),
                name=result.get("name", "Recipe from Image"),
                description=result.get("description"),
                ingredients=result.get("ingredients", []),
                instructions=result.get("instructions", []),
                cuisine_type=result.get("cuisine_type"),
                prep_time_minutes=result.get("prep_time_minutes"),
                cook_time_minutes=result.get("cook_time_minutes"),
                servings=result.get("servings"),
                difficulty=result.get("difficulty"),
                is_ai_generated=True,
            )
            db.add(recipe)
            await db.commit()
            await db.refresh(recipe)
            recipe_id = str(recipe.id)

        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id,
            "result": {**result, "id": recipe_id},
            "error": None,
        })

        # Clean up image from Redis
        await redis.delete(f"image_job:{job_id}", f"image_job:{job_id}:mime")

    except Exception as exc:
        from app.services.ai_service import AIRateLimitError

        if isinstance(exc, AIRateLimitError):
            error_msg = exc.user_message
        else:
            logger.error("ai_image_to_recipe_task_failed", job_id=job_id, user_id=user_id, error=str(exc))
            error_msg = "Something went wrong — please try again."
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id, "result": None, "error": error_msg,
        })
    finally:
        task_processing_duration.labels(task_type="ai_image_to_recipe").observe(time.time() - start)


async def ai_parse_url_task(
    ctx: dict, *, url: str, user_id: str
) -> None:
    """Import a recipe from a URL (web scraping + optional LLM extraction)."""
    start = time.time()
    redis = ctx["redis"]
    db_session = ctx["db_session"]
    logger.info("ai_parse_url_task_start", url=url, user_id=user_id)

    try:
        from app.services.url_import_service import import_recipe_from_url

        result = await import_recipe_from_url(url)

        if result.get("error"):
            await publish_event(redis, user_id, "ai_job_complete", {
                "job_id": None, "result": None, "error": result["error"],
            })
            return

        # Create recipe in DB
        async with db_session() as db:
            recipe = Recipe(
                user_id=UUID(user_id),
                name=result.get("name", "Imported Recipe"),
                description=result.get("description"),
                ingredients=result.get("ingredients", []),
                instructions=result.get("instructions", []),
                cuisine_type=result.get("cuisine_type"),
                prep_time_minutes=result.get("prep_time_minutes"),
                cook_time_minutes=result.get("cook_time_minutes"),
                servings=result.get("servings"),
                difficulty=result.get("difficulty"),
                image_url=result.get("image_url"),
                source_url=result.get("source_url", url),
                is_ai_generated=True,
            )
            db.add(recipe)
            await db.commit()
            await db.refresh(recipe)
            recipe_id = str(recipe.id)

        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": None,
            "result": {**result, "id": recipe_id},
            "error": None,
        })

    except Exception as exc:
        from app.services.ai_service import AIRateLimitError

        if isinstance(exc, AIRateLimitError):
            error_msg = exc.user_message
        else:
            logger.error("ai_parse_url_task_failed", url=url, user_id=user_id, error=str(exc))
            error_msg = "Something went wrong — please try again."
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": None, "result": None, "error": error_msg,
        })
    finally:
        task_processing_duration.labels(task_type="ai_parse_url").observe(time.time() - start)


# ---------------------------------------------------------------------------
# Lifecycle hooks
# ---------------------------------------------------------------------------


async def startup(ctx: dict) -> None:
    """Worker startup: create DB engine, Redis client, connect Milvus."""
    import redis.asyncio as aioredis

    from app.vector.milvus_client import connect as milvus_connect
    from app.vector.milvus_client import init_collection

    logger.info("worker_startup")

    engine = create_async_engine(
        settings.DATABASE_URL,
        pool_size=5,
        max_overflow=5,
    )
    ctx["db_session"] = async_sessionmaker(engine, expire_on_commit=False)
    ctx["engine"] = engine
    ctx["redis"] = aioredis.from_url(
        settings.REDIS_URL, decode_responses=True
    )

    try:
        milvus_connect()
        init_collection()
    except Exception as exc:
        logger.warning("worker_milvus_init_failed", error=str(exc))

    logger.info("worker_startup_complete")


async def shutdown(ctx: dict) -> None:
    """Worker shutdown: dispose engine, close Redis."""
    logger.info("worker_shutdown")

    engine = ctx.get("engine")
    if engine:
        await engine.dispose()

    redis_client = ctx.get("redis")
    if redis_client:
        await redis_client.close()

    logger.info("worker_shutdown_complete")


# ---------------------------------------------------------------------------
# arq WorkerSettings
# ---------------------------------------------------------------------------


class WorkerSettings:
    """arq worker configuration.

    Start with: arq app.worker.WorkerSettings
    """

    functions = [
        compute_embedding,
        ai_recipe_generation_task,
        ai_parse_task,
        recipe_qa_task,
        ai_image_to_recipe_task,
        ai_parse_url_task,
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = settings.arq_redis_settings
    max_jobs = 10
    job_timeout = 120
    keep_result = 3600
    retry_jobs = True
    max_tries = 3
