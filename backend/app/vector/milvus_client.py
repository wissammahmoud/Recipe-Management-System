"""Milvus vector store client for recipe embeddings.

Manages the recipe_text_embeddings collection with HNSW index (768-dim,
COSINE metric). All operations are wrapped in try/except for graceful
degradation — if Milvus is down, functions return empty results or False.

UUID-to-int64 mapping: struct.unpack(">q", uuid.bytes[:8])[0] provides a
deterministic primary key. The original UUID is stored in the recipe_uuid
VARCHAR field for reverse lookup.
"""

import struct
import time
from uuid import UUID

from pymilvus import (
    connections,
    Collection,
    CollectionSchema,
    FieldSchema,
    DataType,
    utility,
)
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)
import structlog

from app.config import settings
from app.metrics import milvus_query_duration

logger = structlog.get_logger()

COLLECTION_NAME = "recipe_text_embeddings"
EMBEDDING_DIM = 768


def _uuid_to_int64(uuid_val: UUID) -> int:
    """Convert UUID to int64 for Milvus primary key.

    Uses the first 8 bytes of the UUID packed as a big-endian signed int64.
    Deterministic and reversible via the recipe_uuid VARCHAR field.
    """
    return struct.unpack(">q", uuid_val.bytes[:8])[0]


@retry(
    retry=retry_if_exception_type((ConnectionError, TimeoutError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    reraise=True,
)
def connect() -> None:
    """Connect to Milvus. Call once at startup."""
    try:
        connections.connect(
            alias="default",
            host=settings.MILVUS_HOST,
            port=settings.MILVUS_PORT,
        )
        logger.info(
            "milvus_connected",
            host=settings.MILVUS_HOST,
            port=settings.MILVUS_PORT,
        )
    except Exception as e:
        logger.warning("milvus_connection_failed", error=str(e))


def init_collection() -> Collection | None:
    """Create the recipe_text_embeddings collection if it doesn't exist.

    Sets up HNSW index with M=16, efConstruction=256, COSINE metric.
    Returns the collection on success, None on failure.
    """
    try:
        if utility.has_collection(COLLECTION_NAME):
            logger.info("milvus_collection_exists", name=COLLECTION_NAME)
            collection = Collection(COLLECTION_NAME)
            collection.load()
            return collection

        schema = CollectionSchema(
            fields=[
                FieldSchema(
                    name="id",
                    dtype=DataType.INT64,
                    is_primary=True,
                ),
                FieldSchema(
                    name="recipe_uuid",
                    dtype=DataType.VARCHAR,
                    max_length=36,
                ),
                FieldSchema(
                    name="embedding",
                    dtype=DataType.FLOAT_VECTOR,
                    dim=EMBEDDING_DIM,
                ),
                FieldSchema(
                    name="cuisine_type",
                    dtype=DataType.VARCHAR,
                    max_length=50,
                ),
            ],
            description="Recipe text embeddings from RecipeBERT",
        )
        collection = Collection(name=COLLECTION_NAME, schema=schema)

        # Create HNSW index for approximate nearest neighbor search
        collection.create_index(
            field_name="embedding",
            index_params={
                "index_type": "HNSW",
                "metric_type": "COSINE",
                "params": {"M": 16, "efConstruction": 256},
            },
        )
        collection.load()
        logger.info("milvus_collection_created", name=COLLECTION_NAME)
        return collection
    except Exception as e:
        logger.warning("milvus_init_failed", error=str(e))
        return None


def _get_collection() -> Collection | None:
    """Get the Milvus collection, handling connection errors gracefully."""
    try:
        if not utility.has_collection(COLLECTION_NAME):
            return init_collection()
        return Collection(COLLECTION_NAME)
    except Exception as e:
        logger.warning("milvus_get_collection_failed", error=str(e))
        return None


async def upsert_embedding(
    recipe_uuid: UUID,
    embedding: list[float],
    cuisine_type: str | None = None,
) -> bool:
    """Upsert a recipe embedding into Milvus.

    Deletes any existing entry for the recipe UUID, then inserts the new
    embedding. Returns True on success, False on failure.
    """
    try:
        collection = _get_collection()
        if not collection:
            return False

        pk = _uuid_to_int64(recipe_uuid)

        # Delete existing entry if any
        collection.delete(expr=f"id == {pk}")

        # Insert new entry
        collection.insert([
            [pk],
            [str(recipe_uuid)],
            [embedding],
            [cuisine_type or ""],
        ])
        collection.flush()
        logger.info("milvus_upserted", recipe_uuid=str(recipe_uuid))
        return True
    except Exception as e:
        logger.warning(
            "milvus_upsert_failed",
            recipe_uuid=str(recipe_uuid),
            error=str(e),
        )
        return False


async def delete_embedding(recipe_uuid: UUID) -> bool:
    """Delete a recipe embedding from Milvus.

    Returns True on success, False on failure.
    """
    try:
        collection = _get_collection()
        if not collection:
            return False

        pk = _uuid_to_int64(recipe_uuid)
        collection.delete(expr=f"id == {pk}")
        collection.flush()
        logger.info("milvus_deleted", recipe_uuid=str(recipe_uuid))
        return True
    except Exception as e:
        logger.warning("milvus_delete_failed", error=str(e))
        return False


async def search_similar(
    query_vector: list[float],
    top_k: int = 10,
    cuisine_filter: str | None = None,
    exclude_uuids: list[str] | None = None,
) -> list[dict]:
    """Search for similar recipes using approximate nearest neighbor search.

    Returns a list of dicts with keys: recipe_uuid, score, cuisine_type.
    Applies optional cuisine_type filter and excludes specified UUIDs.
    If Milvus is unavailable, returns an empty list.
    """
    try:
        collection = _get_collection()
        if not collection:
            return []

        search_params = {"metric_type": "COSINE", "params": {"ef": 128}}

        expr = None
        if cuisine_filter:
            expr = f'cuisine_type == "{cuisine_filter}"'

        # Request extra results to account for excluded UUIDs
        limit = top_k + (len(exclude_uuids) if exclude_uuids else 0)

        start = time.time()
        results = collection.search(
            data=[query_vector],
            anns_field="embedding",
            param=search_params,
            limit=limit,
            output_fields=["recipe_uuid", "cuisine_type"],
            expr=expr,
        )
        duration = time.time() - start
        milvus_query_duration.observe(duration)

        hits = []
        for hit in results[0]:
            uuid_str = hit.entity.get("recipe_uuid")
            if exclude_uuids and uuid_str in exclude_uuids:
                continue
            hits.append({
                "recipe_uuid": uuid_str,
                "score": hit.score,
                "cuisine_type": hit.entity.get("cuisine_type"),
            })
            if len(hits) >= top_k:
                break

        logger.debug(
            "milvus_search",
            results_count=len(hits),
            duration_ms=round(duration * 1000),
        )
        return hits
    except Exception as e:
        logger.warning("milvus_search_failed", error=str(e))
        return []
