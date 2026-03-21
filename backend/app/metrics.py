"""Custom Prometheus metrics for the Recipe Management System.

Exported at /metrics endpoint via prometheus-fastapi-instrumentator.
Imported and used by cache, vector, websocket, worker, and ai_service modules.
"""

from prometheus_client import Counter, Histogram, Gauge

# --- Redis Cache Metrics ---

redis_cache_hits = Counter(
    "redis_cache_hits_total",
    "Total Redis cache hits",
    ["key_type"],  # recipe, user_recipes, search, hyde_vector
)

redis_cache_misses = Counter(
    "redis_cache_misses_total",
    "Total Redis cache misses",
    ["key_type"],
)

# --- Milvus Metrics ---

milvus_query_duration = Histogram(
    "milvus_query_duration_seconds",
    "Milvus query latency in seconds",
    buckets=[0.01, 0.025, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0],
)

# --- WebSocket Metrics ---

websocket_connections = Gauge(
    "websocket_connections_active",
    "Number of active WebSocket connections",
)

# --- Task Queue Metrics ---

task_queue_depth = Gauge(
    "task_queue_depth",
    "Number of pending tasks in the queue",
    ["queue"],  # default
)

task_processing_duration = Histogram(
    "task_processing_duration_seconds",
    "Time to process a background task in seconds",
    ["task_type"],  # compute_embedding, ai_generation, ai_parse, recipe_qa, ai_image_to_recipe, ai_parse_url
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0],
)

# --- AI API Metrics ---

ai_api_call_duration = Histogram(
    "ai_api_call_duration_seconds",
    "AI API call latency in seconds",
    ["provider", "model"],  # provider: openrouter, google, openai; model: specific model name
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 15.0, 30.0],
)

ai_api_errors = Counter(
    "ai_api_errors_total",
    "Total AI API errors",
    ["provider", "error_type"],  # error_type: timeout, rate_limit, server_error, auth_error, etc.
)
