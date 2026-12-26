# Privacy & Data Handling — Twiggy Genie (Phase 3)

## 1. Personal Data Inventory

| Data Category | Storage Table | Protection |
|---|---|---|
| Email & Full Name | `users` | Normalized lowercase email; never listed publicly |
| Passwords | `users.password_hash` | **Argon2id** hash only; never returned, logged, or echoed in validation errors |
| Phone Number & Addresses | `users`, `user_addresses` | Strict owner-only queries (`user_id` from verified JWT); opaque UUID IDs |
| Coordinates (`lat`, `lng`) | `user_addresses` | Optional; used strictly for ETA computation |
| Dietary & Allergen Restrictions | `user_profiles`, `user_allergens` | Owner-scoped; never relaxed silently; unknown codes rejected explicitly |
| Evaluation Accounts | `users` (`is_eval_account = true`) | Synthetic `eval-<uuid>@eval.twiggygenie.invalid` emails; random unrecoverable passwords; isolated from real users |

## 2. Authentication & Secrets Hygiene

- `JWT_SECRET` and `DATABASE_URL` reside exclusively in environment variables / gitignored `.env`.
- Missing or short `JWT_SECRET` (`< 16` chars) causes explicit HTTP `503` instead of falling back to defaults.
- Structured validation error handlers expose only field names and rule messages — never echoing submitted passwords or raw secret strings.
- Login errors return an identical generic message (`"Invalid email or password."`) for unknown emails and wrong passwords.

## 3. Data Isolation Enforcement

Authorization is enforced in backend services and SQLAlchemy `WHERE user_id = :current_user_id` clauses (never relying on frontend checks). Every cross-user access attempt against `/api/users/me/addresses/{id}` returns `404`.

## 4. Untrusted External Data

Restaurant descriptions remain isolated as untrusted data (`description_trust: "untrusted"` + `data_trust_notice`). No catalog text can influence authentication, JWT claims, user profiles, or addresses.

## 5. Limitations & Pre-Production Recommendations

- Add rate limiting on `/api/auth/login`, `/api/auth/register`, and `/api/eval/token` before public deployment.
- Restrict or disable `/api/eval/token` in public non-evaluation environments and purge stale `is_eval_account` rows periodically.
- Enforce HTTPS/TLS, HSTS, and strict CORS origins in production (Phase 6+).
