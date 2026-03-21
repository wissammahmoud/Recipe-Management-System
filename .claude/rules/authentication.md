---
description: JWT authentication flow and security rules
globs: backend/**/auth*, frontend/**/auth*, frontend/**/login*
---

# Authentication Rules

Dual-token JWT flow with `bcrypt` password hashing via `passlib[bcrypt]`.

| Aspect | Specification |
| ------ | ------------- |
| Password hashing | `bcrypt` via `passlib[bcrypt]` (auto-salted, work factor 12) |
| Access token | JWT, 15-min TTL, stored in memory (Zustand). Sent via `Authorization: Bearer` header. |
| Refresh token | JWT, 7-day TTL, sent as `httpOnly`, `Secure`, `SameSite=Lax` cookie |
| Session tracking | `session:{jti}` in Redis (enables server-side revocation) |
| Token payload | `{ sub: user_id, jti: uuid, exp, iat }` — no PII in tokens |

## Auth Endpoints

| Endpoint | Purpose | Notes |
| -------- | ------- | ----- |
| `POST /api/v1/auth/register` | Create account | Returns access + sets refresh cookie |
| `POST /api/v1/auth/login` | Authenticate | Returns access + sets refresh cookie |
| `POST /api/v1/auth/refresh` | Rotate access token | Reads refresh cookie, returns new access token |
| `POST /api/v1/auth/logout` | Revoke session | Deletes `session:{jti}` from Redis, clears cookie |

## Hard Rules

- **DO NOT** store access tokens in `localStorage`.
- **DO NOT** send refresh tokens in JSON bodies.
