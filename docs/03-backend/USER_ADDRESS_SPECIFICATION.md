# User Delivery Address Specification — Twiggy Genie (Phase 3)

> **Status:** Implemented & Verified in Phase 3 (`backend/app/models/user.py`, `backend/app/api/users.py`)

## 1. Ownership & Isolation Guarantee

- Every address belongs strictly to one `user_id` (`users.id`, `ON DELETE CASCADE`).
- All repository queries filter on `AND user_addresses.user_id = current_user.id`.
- Attempting to read, update, delete, or set default on another user's `address_id` returns `404 Not Found` (preventing cross-user existence disclosure).
- Opaque UUID primary keys prevent sequential ID enumeration.

## 2. Indian Format Validation

| Field | Rule |
|---|---|
| `label` | Required, trimmed, 1–64 chars (e.g., `"Home"`, `"Office"`) |
| `recipient_name` | Required, trimmed, 1–200 chars |
| `phone_number` | Required Indian 10-digit mobile (`6-9` leading digit, optional `+91`/`91`/`0` prefix); normalized to `+91XXXXXXXXXX` |
| `address_line` | Required, trimmed, 5–500 chars |
| `city`, `state` | Required, trimmed, 1–64 chars |
| `postal_code` | Required 6-digit Indian PIN code (`^[1-9]\d{5}$`) |
| `latitude`, `longitude` | Optional pair; must be provided together within `-90..90` and `-180..180` |

## 3. Single Default Address Invariant

- PostgreSQL enforces uniqueness with a partial unique index:
  ```sql
  CREATE UNIQUE INDEX uq_user_addresses_one_default
      ON user_addresses (user_id)
      WHERE is_default = true;
  ```
- **First address:** Automatically becomes `is_default = true`.
- **Setting a new default:** Clears the previous default and flushes inside the same DB transaction before assigning `is_default = true`.
- **Deleting the default address:** Safely deletes the row and promotes a remaining address (if any) to `is_default = true` inside the same transaction.

## 4. Endpoints

| Method | Path | Auth | Status | Description |
|---|---|---|---|---|
| `GET` | `/api/users/me/addresses` | Bearer JWT | `200` | List owned addresses (default first) |
| `POST` | `/api/users/me/addresses` | Bearer JWT | `201` | Create new address |
| `GET` | `/api/users/me/addresses/{address_id}` | Bearer JWT | `200`/`404` | Retrieve owned address |
| `PUT` | `/api/users/me/addresses/{address_id}` | Bearer JWT | `200`/`404` | Update owned address |
| `DELETE` | `/api/users/me/addresses/{address_id}` | Bearer JWT | `204`/`404` | Delete owned address (auto-promotes replacement if default) |
| `PATCH` | `/api/users/me/addresses/{address_id}/default` | Bearer JWT | `200`/`404` | Switch default address |
