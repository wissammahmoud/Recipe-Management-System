---
description: Testing conventions and requirements
globs: backend/**/test*, frontend/**/test*, **/*.test.*, **/*.spec.*
---

# Testing Rules

- Backend: `pytest` + `pytest-asyncio` + `httpx.AsyncClient` for API tests.
- Frontend: Vitest + React Testing Library.
- Every P0 scenario from the PRD must have at least one integration test.
- Use fixtures/factories for test data. Never seed production DB in tests.
