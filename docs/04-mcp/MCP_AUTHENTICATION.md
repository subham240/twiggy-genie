# MCP Authentication — Twiggy Genie (Phase 5)

## 1. Mechanism

All requests to `/mcp` (except `OPTIONS` CORS preflight) are guarded by `BearerJWTAuthMiddleware` (`mcp-server/app/auth.py`):

1. Extracts `Authorization: Bearer <JWT>`.
2. Reuses backend `app.core.security.decode_access_token(token, settings)` — strictly pinned **`HS256`**, verifies signature, `exp`, `iat`, `typ == "access"`, and UUID `sub`.
3. Queries PostgreSQL `users` table to verify account exists (`401` if missing) and `is_active = true` (`403` if inactive).
4. Binds `AuthenticatedPrincipal(user_id, email)` into a Python `ContextVar` strictly scoped to that single HTTP request, always reset in a `finally:` block.

## 2. Security Guarantees

- **Zero duplicate JWT systems:** Single verifier shared between FastAPI Commerce API and MCP Server.
- **No session-ID authentication:** `stateless_http=True` ensures every request re-authenticates via Bearer JWT.
- **No tool-arg spoofing:** None of the 8 tools accept `user_id`, `price`, `total`, or `confirmed=true`.
- **No token logging:** Bearer tokens and `JWT_SECRET` are never written to logs or error payloads.
- **Fail-closed config:** Missing or weak `JWT_SECRET` returns HTTP `503`.
