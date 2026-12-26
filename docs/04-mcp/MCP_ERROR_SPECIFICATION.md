# MCP Error Specification — Twiggy Genie (Phase 5)

## 1. HTTP-Level Errors (Auth & Transport)

Returned before MCP tool execution:

| HTTP Status | Code | Cause |
|---|---|---|
| `401` | `UNAUTHORIZED` | Missing, malformed, expired, invalid-signature, or unknown-user Bearer JWT |
| `403` | `FORBIDDEN` | Inactive user account (`is_active = false`) or disallowed `Origin` header |
| `503` | `SERVICE_UNAVAILABLE` / `DATABASE_ERROR` | Missing/weak `JWT_SECRET` or DB error during auth lookup |

## 2. Tool-Level Errors (`isError = true`)

Raised via `mcp.server.mcpserver.exceptions.ToolError` with machine-readable JSON:
```json
{
  "error": {
    "code": "ALLERGEN_CONFLICT",
    "message": "Dish 'Rava Upma' contains restricted allergen(s): gluten.",
    "status_code": 422
  }
}
```

### Standard Tool Error Codes
- `VALIDATION_ERROR` (`422`) — Invalid input range, UUID, ID format, or short `confirmation_id`.
- `RESTAURANT_NOT_FOUND` (`404`), `DISH_NOT_FOUND` (`404`), `ADDRESS_NOT_FOUND` (`404`), `ORDER_NOT_FOUND` (`404`), `CONFIRMATION_NOT_FOUND` (`404`).
- `RESTAURANT_CLOSED` (`409`), `DISH_UNAVAILABLE` (`409`), `CART_RESTAURANT_MISMATCH` (`409`), `EMPTY_CART` (`409`).
- `DIETARY_CONFLICT` (`422`), `DIETARY_UNKNOWN` (`422`), `ALLERGEN_CONFLICT` (`422`), `ALLERGEN_UNKNOWN` (`422`).
- `CONFIRMATION_EXPIRED` (`409`), `CONFIRMATION_ALREADY_USED` (`409`), `CONFIRMATION_INVALIDATED` (`409`), `HIGH_VALUE_CONFIRMATION_REQUIRED` (`409`).
- `ORDER_NOT_CANCELLABLE` (`409`), `INVALID_STATUS_TRANSITION` (`409`).
- `DATABASE_ERROR` (`503`), `INTERNAL_SERVER_ERROR` (`500`) — stack traces, SQL, and JWT secrets are never exposed.
