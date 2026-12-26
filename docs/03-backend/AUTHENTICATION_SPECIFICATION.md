# Authentication Specification — Twiggy Genie (Phase 3)

> **Status:** Implemented & Verified in Phase 3 (`backend/app/core/security.py`, `backend/app/api/auth.py`, `backend/app/api/eval.py`)

## 1. Password Hashing (`argon2-cffi`)

- Algorithm: **Argon2id** (`argon2.PasswordHasher()` defaults — memory-hard, salted, constant-time verification).
- Plaintext passwords are never persisted, returned, or logged.
- Validation errors mask raw input values (returning only field name + rule message).
- Unknown-email login attempts execute a dummy Argon2id verification (`burn_dummy_password_check`) to reduce timing disparity against email enumeration.

### Password Strength Policy (Registration)
- Length: `8` to `128` characters.
- Must contain at least **one letter** and **one digit**.
- Email addresses normalized via `email.strip().lower()`.

## 2. JWT Access Tokens (`PyJWT`)

- Algorithm: **`HS256`** (strictly pinned in `ALLOWED_JWT_ALGORITHMS`; `none` and mismatched algorithms rejected).
- Secret source: `JWT_SECRET` environment variable (minimum 16 chars; fails fast with HTTP `503` if unset or weak — zero hardcoded fallback).
- Expiry source: `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` (default `60`).
- Required claims:
  - `sub`: Authenticated user UUID (`users.id`).
  - `iat`: Issued-at UTC epoch.
  - `exp`: Expiration UTC epoch.
  - `typ`: `"access"` (rejects tokens missing/altering type).
  - `jti`: Unique random UUID per issued token.

## 3. Reusable FastAPI Auth Dependency (`get_current_user`)

Uses `HTTPBearer(auto_error=False)`:
1. Rejects missing or non-Bearer `Authorization` headers (`401`).
2. Verifies signature, expiration, `typ == "access"`, and UUID `sub` (`401`).
3. Fetches live `User` row from PostgreSQL (`401` if absent).
4. Rejects deactivated accounts (`is_active = false`, `403`).
5. Supplies the authoritative DB `User` object to route handlers — client-supplied `user_id` values are never accepted.

## 4. Endpoints

| Method | Path | Auth | Behavior |
|---|---|---|---|
| `POST` | `/api/auth/register` | Public | Validates fields, checks duplicate email (`409`), hashes password, creates `users` + default `user_profiles` row atomically (`201`). Returns `UserPublic`. |
| `POST` | `/api/auth/login` | Public | Constant-shape verification (`401` generic error on wrong email/password, `403` inactive). Returns `{ access_token, token_type: "bearer", expires_in }`. |
| `GET` | `/api/auth/me` | Bearer JWT | Returns authenticated `UserPublic` (never includes `password_hash` or `is_eval_account`). |
| `POST` | `/api/eval/token` | Public (Eval contract) | Creates fresh isolated eval user (`is_eval_account = true`), profile (`diet`, `city`, `budget`), and allergen restrictions; returns exact `{ "token": "..." }`. |

## 5. Evaluator Endpoint Deployment Restrictions

`POST /api/eval/token` preserves the exact grading contract without hardcoded tokens or overwriting real users (unique `eval-<uuid>@eval.twiggygenie.invalid` email + random 256-bit password hashed with Argon2id).

**Deployment note:** In public production environments, rate-limit this route, restrict it via IP/network policy or environment flag, and schedule cleanup for expired `is_eval_account = true` rows.

## 6. Known Phase 3 Limitations

- No refresh tokens, server-side JWT revocation list, MFA, or password-reset email flow yet (access tokens expire naturally via `exp`).
- No built-in application-level rate limiting middleware yet (recommended before public deployment).
