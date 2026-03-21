# Product Requirements Document

## Recipe Management System — Interview Assessment Project

| Field               | Detail                                          |
| ------------------- | ----------------------------------------------- |
| **Author**          | Engineering Team                                |
| **Status**          | Draft — Ready for Review                        |
| **Created**         | March 2026                                      |
| **Target Delivery** | 2-week assessment window                        |
| **Stakeholders**    | Hiring Panel (Engineering + Product), Candidate |

---

## 1. Intent & Problem Statement

### Who

An **AI engineering candidate** building this as a take-home assessment. End users are home cooks, meal planners, and food enthusiasts who need a centralized place to manage their recipe collection and discover new ideas through AI.

### What

A **deployed, multi-user Recipe Management System** with AI-powered features — functioning as both a personal recipe book and a social recipe-sharing platform. The system is architected as a **production-grade, container-orchestrated platform** with real-time communication, vector-powered semantic search, intelligent caching, async task processing, and deep observability — delivering an engineering-quality demo, not a prototype.

### Why

The project evaluates the candidate's ability to deliver a production-grade, full-stack application that demonstrates: systems architecture and container orchestration, data modeling across relational + vector databases, real-time communication patterns, search architecture (keyword + semantic), AI integration creativity, multi-tenancy, caching strategy, observability maturity, and deployment competency.

### Constraints

- Must be **deployed to a live URL** (not localhost) — the entire stack boots via `docker compose up`.
- Must include **source code + README** with setup instructions.
- Must support **multiple users** with authentication.
- Must include **recipe sharing** across users, with **real-time updates via WebSockets**.
- Must include **AI features** (candidate's choice — creativity is assessed).
- Must demonstrate **production infrastructure patterns**: caching, queuing, vector search, monitoring.

---

## 2. Context & Prior Art

### Competitive Landscape

| Product             | Strengths                             | Gaps This Project Can Fill                            |
| ------------------- | ------------------------------------- | ----------------------------------------------------- |
| Paprika             | Excellent recipe import, offline sync | No AI features, no social sharing, no semantic search |
| Whisk (Samsung)     | Meal planning, smart grocery lists    | Closed ecosystem, limited customization, no real-time |
| Cookpad             | Strong community & sharing            | Weak search, no AI assistance, no vector similarity   |
| Notion/Airtable DIY | Flexible schema                       | No recipe-specific UX, no AI, no observability        |

### Opportunity

Combine the **personal organization** of Paprika with **social sharing** of Cookpad, elevated by **AI-powered features** (generation, parsing, semantic recommendations) and backed by **production-grade infrastructure** (Redis caching, Milvus vector search, Prometheus metrics, WebSocket real-time) that none of the above offer.

---

## 3. Outcomes & KPIs

### Primary Outcomes (Assessment Rubric)

| Outcome               | How Measured                                                                                    |
| --------------------- | ----------------------------------------------------------------------------------------------- |
| Feature completeness  | All minimum features functional at the live URL                                                 |
| Architecture maturity | Docker Compose orchestration, service separation, caching + queuing + vector DB + observability |
| AI integration depth  | Creativity, usefulness, and technical sophistication of AI features                             |
| Real-time capability  | WebSocket events fire correctly for sharing, collaboration, and notifications                   |
| Observability quality | Prometheus dashboards show meaningful application metrics, not just defaults                    |
| UX polish             | Intuitive flows, responsive design, error handling                                              |

### Product KPIs (If This Were a Real Product)

| KPI                           | Target                                 | Rationale                                                |
| ----------------------------- | -------------------------------------- | -------------------------------------------------------- |
| Recipe creation success rate  | ≥ 95%                                  | Core flow must be frictionless                           |
| Search result relevance (P@5) | ≥ 80%                                  | Semantic + keyword hybrid should outperform keyword-only |
| Vector search latency (p95)   | < 200ms                                | Milvus queries must feel instantaneous                   |
| Redis cache hit rate          | ≥ 60% for recipe reads                 | Hot recipes served from cache, reducing DB load          |
| AI feature adoption           | ≥ 40% of sessions                      | AI features should feel natural, not gimmicky            |
| WebSocket delivery rate       | ≥ 99.5%                                | Real-time events must be reliable                        |
| Avg. session duration         | ≥ 3 min                                | Indicates engagement beyond a single lookup              |
| Sharing conversion            | ≥ 15% of users share at least 1 recipe | Social features are discoverable and useful              |

---

## 4. Users & Scenarios

### User Personas

**Persona 1 — "Casual Cook" (Primary)**
Home cook who collects recipes from various sources (websites, family, experimentation). Wants a single searchable place for everything. Tech-comfortable but not technical.

**Persona 2 — "Meal Planner" (Secondary)**
Plans weekly meals, shops from a list, cares about prep time and dietary tags. Values efficiency and filtering.

**Persona 3 — "Social Foodie" (Secondary)**
Enjoys sharing recipes with friends/family, browsing what others have made, and getting inspiration. Values community and discovery.

### Key Scenarios

| #   | Scenario                                                                                                                                                               | Persona         | Priority |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------- | -------- |
| S1  | Add a new recipe with name, ingredients, instructions, and metadata                                                                                                    | All             | P0       |
| S2  | Edit an existing recipe to update ingredient quantities                                                                                                                | Casual Cook     | P0       |
| S3  | Delete a recipe that's no longer wanted                                                                                                                                | All             | P0       |
| S4  | Tag a recipe as "favorite," "to try," or "made before"                                                                                                                 | All             | P0       |
| S5  | Search recipes by name, ingredient, cuisine, or prep time (keyword + semantic)                                                                                         | All             | P0       |
| S6  | Register, log in, and manage personal recipe collection                                                                                                                | All             | P0       |
| S7  | Share a recipe with another user and see real-time notification via WebSocket                                                                                          | Social Foodie   | P0       |
| S8  | Use AI to generate a recipe from available ingredients                                                                                                                 | Casual Cook     | P1       |
| S9  | Use AI to parse unstructured recipe text into structured format                                                                                                        | Casual Cook     | P1       |
| S10 | Get AI-powered recipe recommendations via vector similarity search                                                                                                     | Meal Planner    | P1       |
| S11 | Upload a food image and find visually similar recipes via image embeddings                                                                                             | Social Foodie   | P1       |
| S12 | View Prometheus metrics dashboard for system health and performance                                                                                                    | DevOps/Reviewer | P1       |
| S13 | Ask a natural-language question about a specific recipe (e.g., "Can I substitute butter?") and get a grounded answer                                                   | Casual Cook     | P1       |
| S14 | Perform a vague semantic search (e.g., "something warm and comforting for winter") and get highly relevant results via HyDE                                            | Meal Planner    | P1       |
| S15 | Upload a food photo or screenshot (including an Instagram post screenshot) to extract a structured recipe                                                              | Social Foodie   | P1       |
| S16 | Paste any public HTTPS recipe URL and have the system automatically import it as a structured recipe                                                                   | Casual Cook     | P1       |
| S17 | Paste an Instagram or TikTok reel URL → system fetches post via Supadata API, LLM extracts recipe from caption, thumbnail used as cover image, recipe added to library | Social Foodie   | P1       |

---

## 5. Scope & Non-Goals

### In Scope (MVP)

- **Recipe CRUD** — Create, read, update, delete with full metadata (name, ingredients list, step-by-step instructions, cuisine type, prep time, cook time, servings, difficulty, image upload)
- **Status tagging** — "Favorite," "To Try," "Made Before" (multi-tag allowed)
- **Hybrid search** — Keyword search (PostgreSQL full-text) + semantic search (Milvus vector similarity) with result fusion
- **Authentication & multi-user** — Registration, login, per-user recipe collections
- **Sharing with real-time updates** — Share recipes with specific users or via public link; WebSocket notifications for share events, recipe updates, and collaboration
- **AI features** (minimum 2 of the following):
  - AI recipe generation from ingredient list or prompt
  - AI-powered ingredient/instruction parser (paste unstructured text → structured recipe)
  - Smart recipe recommendations via Milvus vector similarity on recipe embeddings
  - AI nutritional estimation from ingredients
  - AI cuisine/tag auto-classification
  - Image-to-recipe similarity search (upload photo → find similar recipes via image embeddings)
  - Recipe Q&A chatbot grounded in a single recipe's context (RAG over recipe fields)
  - HyDE search: LLM generates a hypothetical recipe description; that description is embedded instead of the raw query
  - Image-to-recipe: upload a food photo or screenshot (e.g., Instagram) → vision LLM extracts structured recipe
  - URL import: paste any public HTTPS recipe URL → schema.org/Recipe JSON-LD fast path with LLM fallback
- **Redis layer** — Smart caching (recipe reads, search results, user sessions) + async task queue (AI generation, embedding computation, image processing)
- **Milvus vector DB** — Recipe text embeddings and optional image embeddings for semantic search and visual similarity
- **Prometheus observability** — Application metrics, endpoint latency histograms, cache hit/miss rates, queue depth, WebSocket connection counts, AI call durations
- **Docker Compose orchestration** — Full stack boots with `docker compose up`: API, frontend, PostgreSQL, Redis, Milvus, Prometheus
- **Deployment** — Live, publicly accessible URL
- **Documentation** — README with architecture diagram, setup instructions, and API docs

### Stretch Goals (Bonus Credit)

- Grafana dashboards pre-configured on top of Prometheus
- Meal planning calendar with drag-and-drop
- Auto-generated grocery lists from selected recipes
- CLIP-based image embeddings for food photo → recipe matching
- Real-time collaborative recipe editing via WebSocket OT/CRDT
- Recipe versioning / fork history
- Dark mode / theme customization
- PWA with offline support and service worker caching
- OpenTelemetry distributed tracing across services

### Non-Goals

- Mobile native apps (iOS/Android) — web-responsive is sufficient
- Payment processing or premium tiers
- Integration with grocery delivery services
- Full social network features (following, feeds, comments beyond sharing)
- Internationalization (i18n) — English-only is acceptable
- HIPAA/medical-grade nutritional compliance
- Kubernetes / Helm — Docker Compose is the orchestration target

---

## 6. UX Flows

### Flow 1: Onboarding & Authentication

```
Landing Page → [Sign Up] → Email/Password Registration → Email Verification (optional) → Dashboard
                [Log In] → Email/Password Auth → Dashboard
                           ↳ WebSocket connection established on auth
                           ↳ JWT stored in httpOnly cookie, session cached in Redis
```

### Flow 2: Recipe Creation (Core)

```
Dashboard → [+ New Recipe] → Recipe Form
  ├── Name, Description
  ├── Ingredients (dynamic add/remove rows: quantity, unit, ingredient name)
  ├── Instructions (ordered steps, rich text optional)
  ├── Metadata (cuisine, prep time, cook time, servings, difficulty)
  ├── Image Upload (drag & drop or file picker)
  ├── Status Tags (favorite / to try / made before) — toggle chips
  └── [Save] →
        ├── Recipe persisted to PostgreSQL
        ├── Redis cache updated (recipe detail + invalidate list caches)
        ├── Background job queued in Redis → compute text embedding → upsert to Milvus
        ├── If image uploaded → background job: compute image embedding → upsert to Milvus
        └── Recipe Detail Page → Confirmation Toast
```

### Flow 3: AI-Assisted Recipe Creation

```
Dashboard → [+ New Recipe] → [✨ AI Generate] →
  Option A: "What ingredients do you have?" →
    Ingredient input → Redis queue: AI generation job → WebSocket streams progress →
    AI generates full recipe → User reviews & edits → Save (triggers embedding pipeline)
  Option B: "Paste recipe text" →
    Raw text input → Redis queue: AI parse job → WebSocket streams progress →
    AI parses into structured fields → User reviews & edits → Save
```

### Flow 4: Search & Discovery

```
Dashboard → Search Bar (always visible, top of page)
  ├── Type-ahead suggestions (Redis-cached popular queries)
  ├── Search executes HYBRID pipeline:
  │     ├── PostgreSQL full-text search (keyword relevance)
  │     ├── Milvus ANN search (semantic similarity on query embedding)
  │     └── Reciprocal Rank Fusion (RRF) merges both result sets
  ├── Filter sidebar/drawer: cuisine, prep time range, tags, ingredients
  └── Results grid/list → Click → Recipe Detail Page (served from Redis cache if warm)

Recipe Detail Page:
  ├── Full recipe display (ingredients, steps, metadata, image)
  ├── "Similar Recipes" section → Milvus k-NN on this recipe's embedding
  ├── Action bar: [Edit] [Delete] [Share] [Tag] [AI Suggest Similar]
  └── If shared: attribution to original author
```

### Flow 5: Image Similarity Search

```
Dashboard → [📷 Search by Photo] →
  Upload food image → Redis queue: compute CLIP/image embedding →
  Milvus ANN search on image embedding collection →
  Return visually similar recipes → Results grid
```

### Flow 6: Recipe Q&A (RAG Chatbot)

```
Recipe Detail Page → [Ask a Question] →
  Chat input: "Can I substitute butter with olive oil?" →
    Request queued in Redis → Worker builds context from recipe fields (name, ingredients,
    instructions, metadata) → LLM generates grounded answer →
    Answer streamed back via WebSocket → Displayed in chat panel on Recipe Detail Page
  Note: answers are scoped to the single recipe; the LLM is instructed not to hallucinate
  beyond what is present in the recipe context.
```

### Flow 7: HyDE Semantic Search

```
Dashboard → Search Bar → User types vague query (e.g., "something warm and comforting for winter") →
  [if FEATURE_HYDE_SEARCH=true]
    LLM generates a hypothetical recipe description matching the query →
    Hypothetical description is embedded via RecipeBERT →
    Milvus ANN search on the hypothetical embedding (instead of raw query embedding) →
    PostgreSQL full-text search runs in parallel on original query →
    RRF merges both result sets → Return results
  [if FEATURE_HYDE_SEARCH=false]
    Falls back to standard query embedding → Milvus ANN + PostgreSQL full-text → RRF
```

### Flow 8: Image-to-Recipe

```
Dashboard → [+ New Recipe] → [📷 Import from Photo] →
  Upload food photo or screenshot (JPEG/PNG/WebP, ≤ 10MB) →
    Multipart upload to API → 202 Accepted with job_id →
    Redis queue: image-to-recipe job →
    Worker: encode image as base64 → vision LLM prompt:
      "Extract a complete structured recipe from this image. Return JSON with:
       name, description, ingredients [{quantity, unit, name}],
       instructions [{step_number, text}], cuisine_type, prep_time_minutes,
       cook_time_minutes, servings, difficulty." →
    WebSocket streams progress (ai_job_progress) →
    On completion: ai_job_complete → structured recipe pre-fills create form →
    User reviews & edits → Save (triggers embedding pipeline)
  Note: Instagram/TikTok screenshots work because the image content is parsed
  directly by the vision LLM, bypassing the need for JS rendering or login.
```

### Flow 9: URL Import

```
Dashboard → [+ New Recipe] → [🔗 Import from URL] →
  User pastes HTTPS URL →
    Client validates: must start with https:// →
    POST /api/v1/recipes/from-url →
      Route handler (sync, before 202):
        ├── SSRF guard: reject private/loopback IPs, non-HTTPS schemes
        └── URL type dispatch:

        [Social URL: instagram.com or tiktok.com]
          ├── Requires FEATURE_SOCIAL_IMPORT=true and SUPADATA_API_KEY
          ├── If FEATURE_SOCIAL_IMPORT=false → 422 with message directing to Image-to-Recipe
          └── Enqueue ai_parse_url_task → 202 Accepted with job_id
              Worker:
                GET https://api.supadata.ai/v1/metadata?url={url}  (x-api-key header)
                Extract: description (caption), media.thumbnailUrl, author.displayName →
                LLM structures caption into recipe schema →
                thumbnail → image_url, author_name → description fallback →
                ai_job_complete → form pre-fills → source_url saved → User saves

        [Regular URL: any public recipe website]
          └── Enqueue ai_parse_url_task → 202 Accepted with job_id
              Worker:
                HTTP GET with 15s timeout, max 5 redirects, User-Agent set →
                Parse HTML with BeautifulSoup4/lxml →
                  Fast path: schema.org/Recipe JSON-LD → parse directly (zero LLM tokens) →
                  Slow path (no JSON-LD): extract readable text → LLM extracts structured recipe →
                ai_job_complete → form pre-fills → source_url saved → User saves
```

### Flow 10: Sharing (Real-Time)

```
Recipe Detail → [Share] →
  ├── "Share with user" → Search users by name/email → Send →
  │     ├── RecipeShare row created in PostgreSQL
  │     ├── WebSocket push to recipient: "User X shared 'Pasta Carbonara' with you"
  │     └── Recipient sees recipe in "Shared With Me" tab instantly (no refresh)
  └── "Copy public link" → Generate shareable URL → Clipboard → Anyone with link can view (read-only)

When owner edits a shared recipe:
  └── WebSocket broadcast to all users with access: "Recipe updated" → UI refreshes automatically
```

### Flow 11: Observability (Reviewer/DevOps)

```
Prometheus UI (http://localhost:9090) →
  ├── Recipe CRUD latency histograms
  ├── Search latency breakdown (PG vs. Milvus vs. total)
  ├── Redis cache hit/miss rates
  ├── Redis queue depth and processing time
  ├── WebSocket active connections gauge
  ├── AI API call duration and error rates
  └── System resource usage (CPU, memory per container)

Optional: Grafana (http://localhost:3001) → Pre-built dashboard with panels for all above
```

### Information Architecture

```
├── Dashboard (My Recipes — grid view with search bar)
│   ├── All Recipes
│   ├── Favorites
│   ├── To Try
│   └── Made Before
├── Shared With Me (real-time updates via WebSocket)
├── Discover / Recommendations (Milvus-powered similarity)
├── Recipe Detail Page
├── Create / Edit Recipe
├── AI Tools (accessible from create flow + standalone)
│   ├── AI Generate (prompt → full recipe)
│   ├── AI Parse (paste text → structured recipe)
│   ├── Image-to-Recipe (upload photo/screenshot → structured recipe)
│   └── Import from URL (paste URL → structured recipe)
├── Image Search (upload photo → find similar)
├── Profile & Settings
└── Public Recipe View (shareable link, no auth required)
```

---

## 7. Functional Requirements

### 7.1 Recipe Management

**FR-1: Create Recipe**

- **Given** an authenticated user on the recipe creation page,
- **When** they fill in recipe name (required), at least one ingredient, at least one instruction step, and click "Save,"
- **Then** the recipe is persisted to PostgreSQL, associated with their user account, a background Redis job computes and stores the text embedding in Milvus, the Redis cache is updated, and they are redirected to the recipe detail page with a success confirmation.

**FR-2: Edit Recipe**

- **Given** an authenticated user viewing a recipe they own,
- **When** they click "Edit," modify any field(s), and click "Save,"
- **Then** the recipe is updated in PostgreSQL, the Redis cache entry is invalidated and refreshed, a background job recomputes the Milvus embedding if text content changed, and all users with shared access receive a WebSocket "recipe_updated" event.

**FR-3: Delete Recipe**

- **Given** an authenticated user viewing a recipe they own,
- **When** they click "Delete" and confirm the destructive action in a confirmation dialog,
- **Then** the recipe is soft-deleted in PostgreSQL, removed from Redis cache, the corresponding Milvus vector is deleted, any shared links return a "Recipe not found" message, and all shared users receive a WebSocket "recipe_deleted" event.

**FR-4: View Recipe**

- **Given** any user (authenticated or via public link),
- **When** they navigate to a recipe detail page,
- **Then** the system first checks Redis cache; on cache hit, the recipe is served directly (<10ms); on cache miss, it is fetched from PostgreSQL, cached in Redis with a TTL, and all recipe fields are displayed in a clean, readable format.

### 7.2 Status Tagging

**FR-5: Apply Status Tags**

- **Given** an authenticated user viewing a recipe they own or a recipe shared with them,
- **When** they click a tag chip ("Favorite," "To Try," "Made Before"),
- **Then** the tag is toggled on/off for that recipe (per-user — does not affect other users' tags), persisted to PostgreSQL, and the UI updates instantly without a full page reload.

**FR-6: Filter by Tags**

- **Given** an authenticated user on their dashboard,
- **When** they select a tag filter (e.g., "Favorites"),
- **Then** only recipes with that tag are displayed; multiple tag filters should be combinable (AND logic).

### 7.3 Search

**FR-7: Hybrid Search (Keyword + Semantic)**

- **Given** any authenticated user,
- **When** they type a query into the search bar,
- **Then** the system executes in parallel: (a) PostgreSQL full-text search on recipe name, ingredients, and description, and (b) Milvus approximate nearest neighbor (ANN) search on the query's text embedding. Results are merged via Reciprocal Rank Fusion (RRF), deduplicated, and returned within 500ms for up to 10,000 recipes.

**FR-8: Filtered Search**

- **Given** any authenticated user using the search interface,
- **When** they apply filters (cuisine type dropdown, prep time range slider, ingredient inclusion/exclusion, status tags),
- **Then** results are narrowed to only recipes matching ALL applied filters (applied as post-filters on the fused result set), and filter state is preserved in the URL for shareability.

**FR-9: Semantic Similar Recipes**

- **Given** a user viewing a recipe detail page,
- **When** the page loads or they click "Find Similar,"
- **Then** the system queries Milvus for the top-5 nearest neighbors to this recipe's embedding vector, excluding the recipe itself, and displays them in a "Similar Recipes" section.

**FR-10: Image Similarity Search**

- **Given** an authenticated user on the image search page,
- **When** they upload a food photograph,
- **Then** a background Redis job computes the image embedding, queries Milvus for the top-10 nearest neighbors in the image embedding collection, and returns matching recipes within 5 seconds.

### 7.4 Authentication & Multi-User

**FR-11: User Registration**

- **Given** a visitor on the registration page,
- **When** they submit a valid email and password (minimum 8 characters),
- **Then** a new account is created in PostgreSQL, a JWT is issued and stored in a secure httpOnly cookie, the session is cached in Redis, a WebSocket connection is established, and they are redirected to the dashboard.

**FR-12: User Login / Logout**

- **Given** a registered user,
- **When** they submit valid credentials,
- **Then** a JWT is issued, the session is cached in Redis, a WebSocket connection is established, and they see their personal dashboard. Logout invalidates the JWT, removes the Redis session, and closes the WebSocket connection.

**FR-13: Data Isolation**

- **Given** two authenticated users,
- **When** User A creates a recipe,
- **Then** User B cannot see, edit, or delete that recipe unless User A explicitly shares it. This is enforced at the API middleware level with row-level ownership checks.

### 7.5 Sharing (Real-Time)

**FR-14: Share with Specific User**

- **Given** an authenticated user viewing a recipe they own,
- **When** they search for another user by email/username and click "Share,"
- **Then** a RecipeShare row is created in PostgreSQL, a WebSocket event `recipe_shared` is pushed to the recipient in real time, and the recipe appears in the recipient's "Shared With Me" section without a page refresh.

**FR-15: Public Link Sharing**

- **Given** an authenticated user viewing a recipe they own,
- **When** they click "Copy Public Link,"
- **Then** a unique, unguessable UUID token is generated and stored on the recipe record, a URL is copied to clipboard, and anyone with the link can view the recipe in read-only mode without authentication.

**FR-16: Revoke Sharing**

- **Given** an authenticated user who has shared a recipe,
- **When** they navigate to sharing settings and remove a user or disable the public link,
- **Then** access is revoked immediately in PostgreSQL; previously shared users receive a WebSocket `share_revoked` event; the public link returns 404.

**FR-17: Real-Time Recipe Updates**

- **Given** User A owns a recipe shared with User B, and both are online,
- **When** User A edits the recipe,
- **Then** User B receives a WebSocket `recipe_updated` event with the changed fields, and the UI updates in place without a page refresh.

### 7.6 AI Features

**FR-18: AI Recipe Generation**

- **Given** an authenticated user in the creation flow,
- **When** they provide a list of available ingredients (or a text prompt like "quick Italian dinner"),
- **Then** the request is queued in Redis, processed by the AI worker, and the AI generates a complete recipe (name, ingredients with quantities, step-by-step instructions, estimated times). Progress is streamed back via WebSocket. The result is presented in an editable preview before saving. Total time ≤ 10 seconds.

**FR-19: AI Recipe Parser**

- **Given** an authenticated user with unstructured recipe text (e.g., copied from a blog),
- **When** they paste the text into the AI parser,
- **Then** the request is queued in Redis, the AI extracts and structures: recipe name, individual ingredients (quantity, unit, name), ordered instruction steps, and metadata (cuisine, prep time) into the recipe form fields, with accuracy ≥ 85% on well-formatted inputs.

**FR-20: AI Smart Recommendations (Vector-Powered)**

- **Given** an authenticated user with ≥ 5 saved recipes,
- **When** they visit the "Discover" section,
- **Then** the system computes a centroid embedding from their recent recipes, queries Milvus for nearest neighbors outside their collection, and presents personalized recommendations. Results are cached in Redis with a 1-hour TTL.

**FR-21: Recipe Q&A (RAG Chatbot)**

- **Given** an authenticated user viewing a recipe detail page (any recipe they have access to),
- **When** they type a natural-language question (e.g., "Can I substitute butter with olive oil?" or "How long does this keep in the fridge?"),
- **Then** the request is enqueued in Redis; the worker constructs a context window from the recipe's name, description, ingredients, and instructions; the LLM generates a grounded answer; the response is streamed back via WebSocket `ai_job_progress` / `ai_job_complete` events and displayed in a chat panel on the page. The LLM is instructed to answer only from the recipe context. Total time ≤ 8 seconds.

**FR-22: HyDE Semantic Search**

- **Given** an authenticated user submitting a search query with `FEATURE_HYDE_SEARCH=true`,
- **When** the query is vague or semantic (e.g., "something warm and comforting for winter"),
- **Then** the system first calls the LLM to generate a short hypothetical recipe description that would match the query; that hypothetical description is embedded via RecipeBERT; the resulting vector is used for Milvus ANN search in place of the raw query embedding. PostgreSQL full-text search still runs on the original query in parallel. Both result sets are merged via RRF. If `FEATURE_HYDE_SEARCH=false`, the system falls back to embedding the raw query directly. HyDE latency overhead must not cause total search response time to exceed 1.5 seconds (p95).

**FR-23: Image-to-Recipe**

- **Given** an authenticated user on the "Import from Photo" page,
- **When** they upload a food photograph or screenshot (JPEG/PNG/WebP, max 10 MB) — including screenshots of Instagram posts — via a multipart form upload,
- **Then** the API returns `202 Accepted` with a `job_id`; the worker encodes the image as base64, sends it to the vision LLM (Qwen3 VL or Gemini) with a structured extraction prompt, and receives a JSON recipe with: name, description, ingredients (quantity, unit, name), instructions (step_number, text), cuisine_type, prep_time_minutes, cook_time_minutes, servings, difficulty. Progress is streamed via WebSocket. On completion the create-recipe form is pre-filled; the user reviews, edits, and saves. The extracted recipe sets `is_ai_generated = true`. Extraction accuracy ≥ 80% on clear food photos.

**FR-24: URL Import**

- **Given** an authenticated user on the "Import from URL" page,
- **When** they submit a valid `https://` URL,
- **Then:**
  - SSRF validation runs **synchronously in the route handler** (before `202`) — reject non-HTTPS, private/loopback IPs (10.x, 172.16–31.x, 192.168.x, 127.x, ::1, link-local).
  - **Social URLs (instagram.com, tiktok.com):** If `FEATURE_SOCIAL_IMPORT=true`, dispatch to Supadata API path — return `202 Accepted` with `job_id`; worker fetches post metadata via `GET https://api.supadata.ai/v1/metadata?url={url}`, passes caption to LLM for structured extraction, thumbnail stored as `image_url`. If `FEATURE_SOCIAL_IMPORT=false`, return `422` with message directing to Image-to-Recipe.
  - **Regular URLs:** Return `202 Accepted` with `job_id`; worker fetches page with 15-second timeout (max 5 redirects, `User-Agent` header set), tries `schema.org/Recipe` JSON-LD fast path (zero LLM tokens), falls back to BeautifulSoup4/lxml text extraction → LLM parse.
  - Progress is streamed via WebSocket. On success, create-recipe form is pre-filled and `source_url` is saved on the recipe.

### 7.7 Caching (Redis)

**FR-25: Read-Through Cache**

- **Given** any recipe detail request,
- **When** the API receives a GET request for a recipe,
- **Then** Redis is checked first (key: `recipe:{id}`); on hit, return cached data; on miss, fetch from PostgreSQL, write to Redis with 15-minute TTL, then return.

**FR-26: Cache Invalidation**

- **Given** any recipe create/update/delete operation,
- **When** the mutation completes in PostgreSQL,
- **Then** the corresponding Redis cache key is immediately invalidated (delete key for update/delete; warm key for create). Search result caches for affected queries are invalidated via tag-based invalidation.

**FR-27: Search Result Caching**

- **Given** a search query,
- **When** the same query + filters combination has been executed within the TTL window (5 minutes),
- **Then** the cached result set is returned directly from Redis, bypassing both PostgreSQL and Milvus.

### 7.8 Async Task Queue (Redis)

**FR-28: Background Job Processing**

- **Given** a task that involves AI API calls, embedding computation, or image processing,
- **When** the task is triggered by a user action,
- **Then** it is enqueued in a Redis queue (via `arq`), processed by a worker container, and the result is delivered to the user via WebSocket callback or polling endpoint. Queue depth is exposed as a Prometheus metric.

### 7.9 Observability (Prometheus)

**FR-29: Application Metrics**

- **Given** the system is running,
- **When** any request is processed,
- **Then** the following metrics are exported to Prometheus at `/metrics`:
  - `http_request_duration_seconds` — histogram by method, endpoint, status code
  - `http_requests_total` — counter by method, endpoint, status code
  - `redis_cache_hits_total` / `redis_cache_misses_total` — counter
  - `milvus_query_duration_seconds` — histogram
  - `websocket_connections_active` — gauge
  - `task_queue_depth` — gauge by queue name
  - `task_processing_duration_seconds` — histogram by task type
  - `ai_api_call_duration_seconds` — histogram by provider, model
  - `ai_api_errors_total` — counter by provider, error type

**FR-30: Prometheus Configuration**

- **Given** the Docker Compose stack is running,
- **When** a reviewer navigates to `http://localhost:9090`,
- **Then** Prometheus is accessible with pre-configured scrape targets for the FastAPI application, and all custom metrics are queryable.

---

## 8. Non-Functional Requirements

### 8.1 Performance SLOs

| Metric                                         | Target        | Measurement                                 |
| ---------------------------------------------- | ------------- | ------------------------------------------- |
| Page load (LCP)                                | < 2.5 seconds | Lighthouse / Web Vitals                     |
| API response time — cached recipe read (p95)   | < 50ms        | Prometheus histogram                        |
| API response time — uncached recipe read (p95) | < 300ms       | Prometheus histogram                        |
| Hybrid search response time (p95)              | < 500ms       | Prometheus histogram (PG + Milvus + fusion) |
| Milvus ANN query latency (p95)                 | < 200ms       | Prometheus histogram                        |
| AI feature response time (p95)                 | < 10 seconds  | Prometheus histogram                        |
| WebSocket message delivery latency (p95)       | < 100ms       | Application-level timing                    |
| Redis cache hit rate (steady state)            | ≥ 60%         | Prometheus counter ratio                    |
| Time to Interactive                            | < 3.5 seconds | Lighthouse                                  |

### 8.2 Reliability

| Requirement                | Target                                                              |
| -------------------------- | ------------------------------------------------------------------- |
| Uptime (assessment period) | ≥ 99%                                                               |
| Data durability            | No data loss during assessment; PostgreSQL persistent volume        |
| Error rate (5xx)           | < 1% of requests                                                    |
| Graceful degradation       | If Milvus is down → fall back to PostgreSQL full-text search only   |
| Graceful degradation       | If Redis is down → bypass cache, serve directly from PostgreSQL     |
| Graceful degradation       | If AI service is unavailable → core CRUD/search must still function |
| WebSocket reconnection     | Auto-reconnect with exponential backoff on disconnect               |
| Docker health checks       | All services define `healthcheck` in `docker-compose.yml`           |

### 8.3 Security

| Requirement          | Implementation                                                                              |
| -------------------- | ------------------------------------------------------------------------------------------- |
| Password storage     | Bcrypt / Argon2 hashed via `passlib`, never plaintext                                       |
| Session management   | JWT (python-jose) with expiration; session state in Redis with TTL                          |
| WebSocket auth       | JWT validated on WebSocket handshake; unauthenticated connections rejected                  |
| Input validation     | Pydantic models on all FastAPI endpoints; sanitize against XSS / SQL injection              |
| Authorization        | Row-level checks via FastAPI dependency injection — users can only modify their own recipes |
| Public link security | UUIDs (uuid4) as tokens — not sequential IDs                                                |
| HTTPS                | Required for deployed URL; WebSocket over WSS                                               |
| CORS                 | Strict origin allowlist in FastAPI middleware                                               |

### 8.4 Scalability (Design Considerations)

- PostgreSQL indexes on searchable fields (name via GIN/tsvector, cuisine_type, prep_time_minutes).
- Milvus collection uses IVF_FLAT or HNSW index for ANN performance at scale.
- AI calls processed async via Redis queue — never block API event loop.
- Image uploads stored in object storage (S3/Cloudinary), not database blobs. Thumbnails generated via background worker.
- FastAPI async endpoints leverage Python asyncio for high concurrency with WebSocket connections.
- Redis caching reduces PostgreSQL read load; cache-aside pattern prevents stale data.
- Architecture is horizontally scalable: API, worker, and frontend containers can scale independently behind a load balancer.

### 8.5 Cost

| Component       | Guideline                                                                                                                                               |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Hosting         | VPS or cloud VM (Fly.io, Railway, DigitalOcean) — Docker Compose requires a persistent host                                                             |
| PostgreSQL      | Runs in Docker (no managed DB cost) or free tier Neon/Supabase for production                                                                           |
| Redis           | Runs in Docker (no managed cost)                                                                                                                        |
| Milvus          | Runs in Docker (Milvus Standalone — single node, ~512MB RAM minimum)                                                                                    |
| Prometheus      | Runs in Docker (minimal resource overhead)                                                                                                              |
| AI API          | OpenRouter (Qwen3 VL 30B A3B Thinking, free tier) · Google AI Studio (Gemini 2.5 Flash) · OpenAI API (GPT-4o mini) — selected via `AI_PROVIDER` env var |
| Image storage   | Free tier Cloudinary or S3                                                                                                                              |
| Embedding model | `alexdseo/RecipeBERT` — self-hosted HTTP service (free, food-domain fine-tuned, 768-dim)                                                                |

---

## 9. System Architecture

### 9.1 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Docker Compose Network                          │
│                                                                         │
│  ┌──────────────┐    ┌──────────────────────────────────────────────┐   │
│  │              │    │            FastAPI Backend                    │   │
│  │  Vite React  │───▶│  ├── REST API (Pydantic models)             │   │
│  │  Frontend    │◀──▶│  ├── WebSocket Hub (/ws)                    │   │
│  │  (Node 20)   │    │  ├── Prometheus metrics (/metrics)          │   │
│  │  Port: 5173  │    │  └── Background task enqueue                │   │
│  │              │    │           Port: 8000                         │   │
│  └──────────────┘    └──────┬──────┬──────┬──────┬────────────────┘   │
│                             │      │      │      │                     │
│                     ┌───────┘      │      │      └───────┐             │
│                     ▼              ▼      ▼              ▼             │
│              ┌────────────┐ ┌──────────┐ ┌────────┐ ┌──────────┐     │
│              │ PostgreSQL │ │  Redis   │ │ Milvus │ │  Worker  │     │
│              │   5432     │ │  6379    │ │ 19530  │ │ (arq)    │     │
│              │            │ │          │ │        │ │          │     │
│              │ • Recipes  │ │ • Cache  │ │ • Text │ │ • AI gen │     │
│              │ • Users    │ │ • Queue  │ │   emb. │ │ • Embed  │     │
│              │ • Shares   │ │ • Session│ │ • Image│ │ • Image  │     │
│              │ • Tags     │ │ • Pub/Sub│ │   emb. │ │   proc.  │     │
│              └────────────┘ └──────────┘ └────────┘ └──────────┘     │
│                                                                         │
│              ┌──────────────┐  ┌──────────────┐                        │
│              │  Prometheus  │  │   Grafana    │                        │
│              │    9090      │  │   3001       │                        │
│              │              │  │  (optional)  │                        │
│              └──────────────┘  └──────────────┘                        │
└─────────────────────────────────────────────────────────────────────────┘
```

### 9.2 Service Inventory

| Service      | Image/Base                                              | Port                         | Purpose                                  | Health Check         |
| ------------ | ------------------------------------------------------- | ---------------------------- | ---------------------------------------- | -------------------- |
| `frontend`   | `node:20-alpine` + Vite build                           | 5173 (dev) / 80 (prod nginx) | React SPA, Tailwind CSS                  | HTTP GET /           |
| `api`        | `python:3.12-slim` + FastAPI                            | 8000                         | REST API, WebSocket hub, metrics         | HTTP GET /health     |
| `worker`     | Same as `api` image                                     | —                            | Async task consumer (arq)                | Custom heartbeat     |
| `postgres`   | `postgres:16-alpine`                                    | 5432                         | Primary data store                       | `pg_isready`         |
| `redis`      | `redis:7-alpine`                                        | 6379                         | Cache, queue broker, pub/sub, sessions   | `redis-cli ping`     |
| `milvus`     | `milvusdb/milvus:v2.4-latest`                           | 19530                        | Vector similarity search                 | HTTP GET /healthz    |
| `prometheus` | `prom/prometheus:latest`                                | 9090                         | Metrics collection & query               | HTTP GET /-/healthy  |
| `grafana`    | `grafana/grafana:latest` (optional)                     | 3001                         | Dashboards                               | HTTP GET /api/health |
| `embeddings` | `ghcr.io/huggingface/text-embeddings-inference:cpu-1.5` | 8080                         | RecipeBERT self-hosted embedding service | HTTP GET /health     |

### 9.3 Key Technology Choices

| Layer                 | Technology                                                              | Rationale                                                                                                                                                                                     |
| --------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Frontend**          | Vite + React 18 + TypeScript + Tailwind CSS                             | Lightning-fast HMR, modern React patterns, utility-first styling                                                                                                                              |
| **State management**  | Zustand or React Query                                                  | Lightweight, WebSocket-friendly state sync                                                                                                                                                    |
| **Backend framework** | FastAPI (Python 3.12, async)                                            | Native async/await, Pydantic validation, auto-generated OpenAPI docs, first-class WebSocket support                                                                                           |
| **WebSocket**         | FastAPI WebSocket + Redis Pub/Sub                                       | Real-time events fan out via Redis Pub/Sub to support multiple API instances                                                                                                                  |
| **ORM / DB access**   | SQLAlchemy 2.0 (async) + Alembic                                        | Async ORM for non-blocking DB access; Alembic for schema migrations                                                                                                                           |
| **Database**          | PostgreSQL 16                                                           | Relational integrity, full-text search (tsvector/GIN), JSONB for flexible fields                                                                                                              |
| **Cache & queue**     | Redis 7                                                                 | Cache-aside pattern for reads; `arq` for async job queue; Pub/Sub for WebSocket fan-out; session storage                                                                                      |
| **Vector DB**         | Milvus 2.4 (Standalone)                                                 | Purpose-built for ANN search; supports HNSW/IVF indexes; handles text + image embedding collections                                                                                           |
| **Embedding model**   | `alexdseo/RecipeBERT` (self-hosted HTTP service via TEI)                | Food-domain fine-tuned BERT; 768-dim; free; worker calls `EMBEDDING_BASE_URL` — no in-container load                                                                                          |
| **AI provider**       | OpenRouter · Google AI Studio · OpenAI (all OpenAI-compatible SDK)      | Provider via `AI_PROVIDER` env var: `openrouter` → Qwen3 VL 30B A3B Thinking · `google` → Gemini 2.5 Flash · `openai` → GPT-4o mini                                                           |
| **Auth**              | JWT (`python-jose`) + `passlib` (bcrypt)                                | Stateless auth with Redis session augmentation for revocation                                                                                                                                 |
| **Observability**     | Prometheus (`prometheus-fastapi-instrumentator`) + optional Grafana     | Zero-config FastAPI integration; Grafana for rich dashboards                                                                                                                                  |
| **HTML parsing**      | `beautifulsoup4` + `lxml`                                               | URL import: parse schema.org/Recipe JSON-LD (fast path) and extract readable text for LLM fallback                                                                                            |
| **Supadata API**      | Third-party social metadata API (`https://api.supadata.ai/v1/metadata`) | Fetches Instagram/TikTok post captions (including full recipe text), thumbnail URL, and author display name without scraping or login. Auth: `x-api-key` header (`SUPADATA_API_KEY` env var). |
| **Containerization**  | Docker Compose v2                                                       | Single command to boot entire stack; service dependency management; named volumes for persistence                                                                                             |

### 9.4 Milvus Collection Schema

**Collection: `recipe_text_embeddings`**

| Field          | Type                | Description                                                       |
| -------------- | ------------------- | ----------------------------------------------------------------- |
| `id`           | INT64 (primary key) | UUID hashed to int64 via `struct.unpack('>q', uuid.bytes[:8])[0]` |
| `recipe_uuid`  | VARCHAR(36)         | Original UUID string for reverse lookups                          |
| `embedding`    | FLOAT_VECTOR(768)   | RecipeBERT output (768-dim, food-domain fine-tuned)               |
| `cuisine_type` | VARCHAR(50)         | Partition key for filtered search                                 |

Index: HNSW (M=16, efConstruction=256) — optimized for recall at low latency.

> **UUID hashing note:** `struct.unpack('>q', uuid.bytes[:8])[0]` takes the first 8 bytes of the UUID as a signed int64. This is deterministic, reversible via `recipe_uuid`, and collision-free at expected data volumes. Always retrieve recipes by `recipe_uuid`, never by `id` alone.

**Collection: `recipe_image_embeddings`** (stretch)

| Field         | Type                | Description                    |
| ------------- | ------------------- | ------------------------------ |
| `id`          | INT64 (primary key) | Maps to recipe                 |
| `recipe_uuid` | VARCHAR(36)         | Original UUID                  |
| `embedding`   | FLOAT_VECTOR(512)   | CLIP image embedding (512-dim) |

Index: IVF_FLAT (nlist=128) — good balance for image search workloads.

### 9.5 Redis Key Schema

| Key Pattern                | Type             | TTL      | Purpose                   |
| -------------------------- | ---------------- | -------- | ------------------------- |
| `recipe:{uuid}`            | STRING (JSON)    | 15 min   | Recipe detail cache       |
| `search:{query_hash}`      | STRING (JSON)    | 5 min    | Search result cache       |
| `session:{jwt_id}`         | STRING (JSON)    | 24 hours | User session / revocation |
| `user:{uuid}:recipes`      | STRING (JSON)    | 10 min   | User's recipe list cache  |
| `ratelimit:ai:{user_uuid}` | STRING (counter) | 24 hours | AI call rate limiting     |
| `queue:default`            | LIST             | —        | arq job queue             |
| `channel:user:{uuid}`      | PUB/SUB          | —        | WebSocket event fan-out   |

### 9.6 WebSocket Event Schema

All events follow a consistent envelope:

```json
{
  "event": "recipe_shared",
  "timestamp": "2026-03-02T12:00:00Z",
  "payload": {}
}
```

| Event             | Direction       | Trigger                       | Payload                                          |
| ----------------- | --------------- | ----------------------------- | ------------------------------------------------ |
| `recipe_shared`   | Server → Client | User shares a recipe          | `{recipe_id, shared_by, recipe_name}`            |
| `recipe_updated`  | Server → Client | Owner edits a shared recipe   | `{recipe_id, changed_fields}`                    |
| `recipe_deleted`  | Server → Client | Owner deletes a shared recipe | `{recipe_id}`                                    |
| `share_revoked`   | Server → Client | Owner revokes share           | `{recipe_id}`                                    |
| `ai_job_progress` | Server → Client | AI task progresses            | `{job_id, status, progress_pct, partial_result}` |
| `ai_job_complete` | Server → Client | AI task finishes              | `{job_id, result}`                               |
| `connection_ack`  | Server → Client | WebSocket established         | `{user_id, connected_at}`                        |

### 9.7 AI Endpoint Reference

All AI endpoints follow the async pattern: return `202 Accepted` with `job_id` → worker processes → WebSocket delivers result.

| Method | Endpoint                       | Auth     | Body / Params                                                | Response                    | Feature Flag              |
| ------ | ------------------------------ | -------- | ------------------------------------------------------------ | --------------------------- | ------------------------- |
| `POST` | `/api/v1/ai/generate`          | Required | `{prompt: str, ingredients: list[str]?}`                     | `202 {job_id}`              | `FEATURE_AI_GENERATION`   |
| `POST` | `/api/v1/ai/parse`             | Required | `{raw_text: str}`                                            | `202 {job_id}`              | `FEATURE_AI_GENERATION`   |
| `POST` | `/api/v1/recipes/from-image`   | Required | `multipart/form-data` — `file: UploadFile`                   | `202 {job_id}`              | `FEATURE_IMAGE_TO_RECIPE` |
| `POST` | `/api/v1/recipes/from-url`     | Required | `{url: str}` (must be `https://`, SSRF-validated in handler) | `202 {job_id}`              | `FEATURE_URL_IMPORT`      |
| `POST` | `/api/v1/recipes/{id}/qa`      | Required | `{question: str}`                                            | `202 {job_id}`              | `FEATURE_RECIPE_QA`       |
| `POST` | `/api/v1/recipes/{id}/fork`    | Required | — (body empty)                                               | `201 {recipe}`              | —                         |
| `GET`  | `/api/v1/jobs/{job_id}/status` | Required | —                                                            | `{status, result?, error?}` | —                         |

**Notes:**

- `/recipes/from-image` accepts JPEG, PNG, WebP; max 10 MB. Server validates MIME type.
- `/recipes/from-url` performs SSRF validation server-side before fetching. For `instagram.com` and `tiktok.com` domains, if `FEATURE_SOCIAL_IMPORT=true` the request is dispatched to the Supadata path (`GET https://api.supadata.ai/v1/metadata?url={url}`) instead of direct HTML fetching; the post caption is passed to the LLM for structured extraction and `media.thumbnailUrl` is stored as `image_url`. If `FEATURE_SOCIAL_IMPORT=false`, Instagram/TikTok return `422`.
- `/recipes/{id}/qa` scopes LLM context to the single recipe identified by `{id}`; enforces `_require_access` ownership check.
- HyDE search is transparent to the caller — it is applied automatically inside `GET /api/v1/search` when `FEATURE_HYDE_SEARCH=true`.

---

## 10. Rollout & Experiment Gates

### Phase 1: Infrastructure & Core Foundation (Days 1–4)

- **Gate:** `docker compose up` boots all 7+ services; health checks pass; API returns 200 on `/health`
- Docker Compose configuration for all services (PostgreSQL, Redis, Milvus, Prometheus, API, Worker, Frontend)
- FastAPI project scaffolding with Pydantic models, SQLAlchemy async, Alembic migrations
- Vite React project with TypeScript, Tailwind CSS, routing
- Recipe CRUD endpoints + basic React forms
- Status tagging implementation
- Prometheus instrumentator wired into FastAPI
- Redis connection pool established

### Phase 2: Search, Cache & Multi-User (Days 5–7)

- **Gate:** Hybrid search returns relevant results for 10+ test queries; Redis cache hit rate > 0% on repeated reads; Milvus collection queryable
- PostgreSQL full-text search with tsvector/GIN index
- Milvus collection creation and embedding pipeline (background worker)
- Hybrid search with Reciprocal Rank Fusion
- Redis read-through cache on recipe detail and search endpoints
- User registration and JWT authentication
- Redis session storage
- Data isolation enforcement

### Phase 3: WebSockets & Sharing (Days 8–9)

- **Gate:** User A shares a recipe; User B receives WebSocket event within 1 second; public link works in incognito
- FastAPI WebSocket hub with JWT auth on handshake
- Redis Pub/Sub for cross-instance event fan-out
- User-to-user sharing with real-time notifications
- Public link generation and revocation
- Recipe update broadcasting to shared users
- Frontend WebSocket client with auto-reconnect

### Phase 4: AI Features (Days 10–12)

- **Gate:** AI generation returns valid structured recipe ≥ 90% of the time; parser correctly extracts fields from 5 test inputs; AI jobs process via Redis queue and report progress via WebSocket
- Redis task queue (arq) with worker container
- AI recipe generation endpoint → queue → worker → WebSocket progress
- AI text parser endpoint
- AI-powered recommendations via Milvus centroid query
- Per-user AI rate limiting via Redis counter
- Prometheus metrics for AI call duration and error rates

### Phase 5: Polish, Observability & Submission (Days 13–14)

- **Gate:** Lighthouse performance score ≥ 70; all documented features work on live URL; Prometheus has ≥ 10 custom metrics queryable; `docker compose up` → fully functional in < 2 minutes
- Prometheus metrics review: verify all custom metrics are populated
- Optional Grafana dashboard with pre-configured panels
- UI/UX polish, responsive design pass, loading states
- Error handling and edge cases (graceful degradation when services are down)
- Write comprehensive README: architecture diagram, setup guide, API docs, design decisions
- Deploy to cloud VM with Docker Compose
- Final smoke test: full user journey end-to-end

### Feature Flags (Recommended)

| Flag                      | Default | Purpose                                                              | Env Var                   |
| ------------------------- | ------- | -------------------------------------------------------------------- | ------------------------- |
| `ai_generation_enabled`   | `true`  | Disable AI generation if API quota exhausted                         | `FEATURE_AI_GENERATION`   |
| `public_sharing_enabled`  | `true`  | Toggle public link feature                                           | `FEATURE_PUBLIC_SHARING`  |
| `recommendations_enabled` | `true`  | Disable if insufficient user data                                    | `FEATURE_RECOMMENDATIONS` |
| `milvus_enabled`          | `true`  | Fall back to PG-only search if Milvus is down                        | `FEATURE_MILVUS_SEARCH`   |
| `hyde_search_enabled`     | `true`  | LLM-enhanced query embedding for semantic search                     | `FEATURE_HYDE_SEARCH`     |
| `recipe_qa_enabled`       | `true`  | RAG chatbot grounded in a single recipe's context                    | `FEATURE_RECIPE_QA`       |
| `image_to_recipe_enabled` | `true`  | Vision LLM extracts structured recipe from uploaded photo/screenshot | `FEATURE_IMAGE_TO_RECIPE` |
| `url_import_enabled`      | `true`  | Import recipe from any public HTTPS URL (JSON-LD + LLM fallback)     | `FEATURE_URL_IMPORT`      |
| `social_import_enabled`   | `true`  | Instagram/TikTok import via Supadata API                             | `FEATURE_SOCIAL_IMPORT`   |
| `image_search_enabled`    | `false` | Stretch goal — disable if CLIP model not loaded                      | `FEATURE_IMAGE_SEARCH`    |

---

## 11. Risks, Decisions, & Open Questions

### Risks

| Risk                                               | Likelihood | Impact | Mitigation                                                                                                                                  |
| -------------------------------------------------- | ---------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Milvus memory consumption too high for small VMs   | Medium     | High   | Use Milvus Standalone (not cluster); limit collection size; set `milvus.yaml` memory caps; document minimum 2GB RAM requirement             |
| Docker Compose resource contention (7+ containers) | Medium     | Medium | Set `mem_limit` and `cpus` per container in compose; document minimum host specs (4 CPU, 8GB RAM)                                           |
| AI API rate limits / costs exceed budget           | Medium     | High   | Implement per-user rate limiting via Redis counter; cache common generations; default to Qwen3 VL 30B (free via OpenRouter) for development |
| Redis single point of failure (no cluster)         | Low        | High   | Graceful degradation: bypass cache on Redis failure; queue falls back to synchronous processing                                             |
| Milvus embedding drift after recipe edits          | Medium     | Low    | Recompute embedding on every recipe text edit; background job ensures consistency                                                           |
| WebSocket connection storms on reconnect           | Low        | Medium | Exponential backoff with jitter on client reconnect; connection rate limiting on server                                                     |
| Cold start time for Docker Compose stack           | Medium     | Low    | Milvus takes 30-60s to initialize; use health check `depends_on` conditions; document expected startup time                                 |
| AI hallucinations generate unsafe recipes          | Medium     | Medium | Add disclaimers on AI-generated content; implement basic food safety validation                                                             |
| Shared recipe data leaks between users             | Low        | High   | Comprehensive FastAPI dependency-injection auth middleware; integration tests for data isolation                                            |
| Prometheus storage grows unbounded                 | Low        | Low    | Set `--storage.tsdb.retention.time=7d` in Prometheus config                                                                                 |

### Key Technical Decisions

| Decision                | Choice                                                                    | Rationale                                                                                                                         |
| ----------------------- | ------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Backend framework       | **FastAPI (Python 3.12, async)**                                          | Native async for WebSocket + high-concurrency; Pydantic validation; auto OpenAPI docs; candidate familiarity                      |
| Frontend framework      | **Vite + React 18 + TypeScript**                                          | Fastest dev server; modern React with hooks; TypeScript for type safety; candidate familiarity                                    |
| Real-time communication | **FastAPI WebSocket + Redis Pub/Sub**                                     | Native WebSocket support in FastAPI; Redis Pub/Sub enables horizontal scaling of API instances                                    |
| Primary database        | **PostgreSQL 16**                                                         | Relational integrity for user–recipe–share relationships; native tsvector full-text search                                        |
| Vector database         | **Milvus 2.4 Standalone**                                                 | Purpose-built ANN search; supports multiple index types; better than pgvector for dedicated embedding workloads at scale          |
| Cache & queue           | **Redis 7**                                                               | Unified solution for caching, job queue, session storage, and Pub/Sub — reduces operational complexity                            |
| Task queue library      | **arq** (async Redis queue)                                               | Native async Python; lightweight; Redis-backed; fits FastAPI's async paradigm better than Celery                                  |
| Observability           | **Prometheus + optional Grafana**                                         | Industry standard; `prometheus-fastapi-instrumentator` gives instant FastAPI metrics; Grafana for dashboards                      |
| Embedding model         | **`alexdseo/RecipeBERT` (self-hosted HTTP service)**                      | Food-domain fine-tuned; 768-dim; free; served via HuggingFace TEI; worker calls `EMBEDDING_BASE_URL` — no in-container model load |
| AI provider             | **OpenRouter · Google AI Studio · OpenAI** (switchable via `AI_PROVIDER`) | One OpenAI-compatible SDK client; provider/model selected by env var — Qwen3 VL 30B (free), Gemini 2.5 Flash, or GPT-4o mini      |
| Auth                    | **JWT (python-jose) + passlib (bcrypt)**                                  | Stateless auth; Redis session augmentation for revocation; no external auth service dependency                                    |
| Containerization        | **Docker Compose v2**                                                     | Single `docker compose up` boots everything; perfect for assessment demo; no K8s complexity                                       |
| Image storage           | **Cloudinary or local volume (MVP)**                                      | Free tier CDN with transforms; local volume as fallback for simplicity                                                            |

### Open Questions

| #    | Question                                                                                                                                                                                                                | Owner        | Deadline |
| ---- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ | -------- |
| OQ-1 | ~~Should recipe sharing support "edit" permissions, or only "view"?~~ **Resolved:** Both `view` and `edit` are implemented. Edit grants full field editing (not delete/re-share).                                       | Candidate    | ✅ Done  |
| OQ-2 | Should AI-generated recipes be visually distinguishable from user-created ones in the UI? **Resolved:** Yes — `is_ai_generated=true` recipes show a `✨ AI` badge in RecipeCard (FocusCards component).                 | Candidate    | ✅ Done  |
| OQ-3 | Is OAuth (Google/GitHub login) expected, or is email/password sufficient? **Resolved:** Email/password only (JWT + bcrypt). OAuth is a non-goal.                                                                        | Hiring Panel | ✅ Done  |
| OQ-4 | ~~Local embedding model vs. OpenAI API?~~ **Resolved:** `alexdseo/RecipeBERT` self-hosted via HuggingFace TEI (768-dim, food-domain fine-tuned, free). Runs as `embeddings` Docker Compose service.                     | Candidate    | ✅ Done  |
| OQ-5 | ~~Should "Shared With Me" recipes be forkable?~~ **Resolved:** Yes — `POST /api/v1/recipes/{id}/fork` creates a copy owned by the current user. Requires `_require_access`. Adds "(forked from @username)" attribution. | Candidate    | ✅ Done  |
| OQ-6 | Minimum host specs for Docker Compose stack — is 4 CPU / 8GB RAM realistic for reviewers? **Resolved:** Minimum 4 CPU / 8GB RAM. Document in README. Milvus alone needs ~512MB.                                         | Candidate    | ✅ Done  |
| OQ-7 | ~~Should Grafana be included in the default compose profile?~~ **Resolved:** Optional — `docker compose --profile monitoring up` only. Default boot is 8 services without Grafana.                                      | Candidate    | ✅ Done  |
| OQ-8 | Is image-based similarity search (CLIP embeddings) in scope for MVP, or strictly a stretch goal? **Resolved:** Stretch goal — `FEATURE_IMAGE_SEARCH=false` by default.                                                  | Candidate    | ✅ Done  |

---

## 12. Data Model (Reference)

```
User
├── id (UUID, primary key)
├── email (unique, indexed)
├── password_hash (bcrypt)
├── display_name
├── created_at
└── updated_at

Recipe
├── id (UUID, primary key)
├── user_id (FK → User, indexed)
├── name (indexed, GIN full-text via tsvector)
├── description (full-text indexed)
├── ingredients (JSONB array: [{quantity, unit, name}])
├── instructions (JSONB array: [{step_number, text}])
├── cuisine_type (indexed, VARCHAR)
├── prep_time_minutes (indexed, INTEGER)
├── cook_time_minutes (INTEGER)
├── servings (INTEGER)
├── difficulty (ENUM: easy | medium | hard)
├── image_url (VARCHAR, nullable)
├── is_ai_generated (BOOLEAN, default false)
├── public_link_token (UUID, nullable, unique)
├── source_url (VARCHAR, nullable — populated when recipe is imported from a URL)
├── embedding_status (ENUM: pending | processing | complete | failed)
├── created_at
├── updated_at
└── deleted_at (soft delete, nullable)

RecipeTag (join table)
├── user_id (FK → User)
├── recipe_id (FK → Recipe)
├── tag (ENUM: favorite | to_try | made_before)
└── UNIQUE(user_id, recipe_id, tag)

RecipeShare
├── id (UUID, primary key)
├── recipe_id (FK → Recipe, indexed)
├── shared_by_user_id (FK → User)
├── shared_with_user_id (FK → User, indexed)
├── permission (ENUM: view | edit)
├── created_at
└── revoked_at (TIMESTAMP, nullable)

-- Generated tsvector column (persisted, auto-updated on row change)
-- Indexes name + description + ingredient names for full-text search.
-- Ingredient names are extracted from JSONB array so "chicken" matches
-- recipes where chicken appears as an ingredient, not just in the title.
ALTER TABLE recipe ADD COLUMN search_vector tsvector
  GENERATED ALWAYS AS (
    to_tsvector('english',
      coalesce(name, '') || ' ' ||
      coalesce(description, '') || ' ' ||
      coalesce(
        (SELECT string_agg(elem->>'name', ' ')
         FROM jsonb_array_elements(ingredients) AS elem),
        ''
      )
    )
  ) STORED;

-- Indexes
CREATE INDEX idx_recipe_search    ON recipe USING GIN(search_vector);
CREATE INDEX idx_recipe_cuisine   ON recipe (cuisine_type);
CREATE INDEX idx_recipe_prep_time ON recipe (prep_time_minutes);
CREATE INDEX idx_recipe_user      ON recipe (user_id);
CREATE INDEX idx_share_recipient  ON recipe_share (shared_with_user_id) WHERE revoked_at IS NULL;
```

---

## 13. Docker Compose Reference

```yaml
# docker-compose.yml (structural reference — not executable)
version: "3.9"

services:
  frontend:
    build: ./frontend
    ports: ["5173:5173"]
    depends_on: [api]

  api:
    build: ./backend
    ports: ["8000:8000"]
    volumes:
      - imagedata:/app/static/images # local image storage (Fix 5)
    environment:
      - DATABASE_URL=postgresql+asyncpg://user:pass@postgres:5432/recipes
      - REDIS_URL=redis://redis:6379/0
      - MILVUS_HOST=milvus
      - MILVUS_PORT=19530
      # AI provider — set one of the three
      - AI_PROVIDER=${AI_PROVIDER} # openrouter | google | openai
      - AI_MODEL=${AI_MODEL} # e.g. qwen/qwen3-next-80b-a3b-instruct:free:free
      - OPENROUTER_API_KEY=${OPENROUTER_API_KEY}
      - GOOGLE_API_KEY=${GOOGLE_API_KEY}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      # Embedding service (RecipeBERT — now an internal Compose service)
      - EMBEDDING_BASE_URL=http://embeddings:80
      - JWT_SECRET=${JWT_SECRET}
      - STATIC_IMAGES_PATH=/app/static/images
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_healthy }
      milvus: { condition: service_healthy }
      embeddings: { condition: service_healthy }

  worker:
    build: ./backend
    command: arq app.worker.WorkerSettings
    environment: # same as api
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_healthy }
      milvus: { condition: service_healthy }
      embeddings: { condition: service_healthy }

  postgres:
    image: postgres:16-alpine
    volumes: [pgdata:/var/lib/postgresql/data]
    environment:
      POSTGRES_DB: recipes
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
    healthcheck:
      test: pg_isready -U user -d recipes
      interval: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    volumes: [redisdata:/data]
    healthcheck:
      test: redis-cli ping
      interval: 5s
      retries: 5

  milvus:
    image: milvusdb/milvus:v2.4-latest
    command: milvus run standalone
    volumes: [milvusdata:/var/lib/milvus]
    environment:
      ETCD_USE_EMBED: "true"
      COMMON_STORAGETYPE: local
    healthcheck:
      test: curl -f http://localhost:9091/healthz
      interval: 10s
      retries: 10
      start_period: 30s

  embeddings:
    image: ghcr.io/huggingface/text-embeddings-inference:cpu-1.5
    command: --model-id alexdseo/RecipeBERT --port 80
    ports: ["8080:80"]
    volumes:
      - hf_cache:/data # cache model weights across restarts
    healthcheck:
      test: curl -f http://localhost:80/health
      interval: 10s
      retries: 10
      start_period: 120s # first boot downloads ~440MB model weights

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
    ports: ["9090:9090"]
    command:
      - --storage.tsdb.retention.time=7d

  grafana: # optional profile
    image: grafana/grafana:latest
    ports: ["3001:3000"]
    volumes:
      - ./monitoring/grafana/dashboards:/var/lib/grafana/dashboards
      - ./monitoring/grafana/provisioning:/etc/grafana/provisioning
    profiles: ["monitoring"]

volumes:
  pgdata:
  redisdata:
  milvusdata:
  imagedata: # uploaded recipe images served at /static/images/
  hf_cache: # RecipeBERT model weights (~440MB, cached across restarts)
```

---

## Appendix: Assessment Evaluation Criteria

For the hiring panel's reference, the PRD aligns with these evaluation dimensions:

| Dimension                 | What to Look For                                                         | PRD Section        |
| ------------------------- | ------------------------------------------------------------------------ | ------------------ |
| **Feature completeness**  | All P0 scenarios functional                                              | §4, §7             |
| **Architecture maturity** | Docker Compose orchestration, service separation, async patterns         | §9, §13            |
| **Infrastructure depth**  | Redis caching + queuing, Milvus vector search, Prometheus observability  | §7.7–7.9, §9.4–9.6 |
| **Real-time capability**  | WebSocket events fire correctly, Redis Pub/Sub fan-out                   | §7.5, §9.6         |
| **AI creativity**         | Novel, useful AI features beyond minimum; vector-powered recommendations | §7.6, §5           |
| **Code quality**          | Tests, error handling, Pydantic models, type safety, documentation       | §8.2, §10          |
| **UX sensibility**        | Intuitive flows, responsive, loading states, graceful degradation        | §6                 |
| **Observability**         | Meaningful Prometheus metrics, not just defaults; optional Grafana       | §7.9, §8.1         |
| **Deployment**            | `docker compose up` → fully functional; documented host requirements     | §13, §11           |
| **Communication**         | Clear README, architecture diagram, API docs, design decision rationale  | §5, §9, §11        |

---

_This document serves as the "human contract" between product intent and engineering execution. All features, priorities, and acceptance criteria should be validated against this PRD during development and review._
