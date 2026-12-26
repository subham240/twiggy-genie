# Order State Machine — Twiggy Genie (Phase 4)

> **Implementation:** `backend/app/services/order_service.py` (`ALLOWED_NEXT_STATUS`, `CANCELLABLE_STATUSES`)  
> **Note:** Transitions beyond `PLACED` are driven by the deterministic development simulator (`POST /api/orders/{order_id}/advance`). No real delivery personnel or GPS tracking is connected.

## 1. Lifecycle Diagram

```mermaid
stateDiagram-v2
    [*] --> PLACED : POST /api/orders/place
    PLACED --> ACCEPTED : advance (requires restaurant.is_open = true)
    ACCEPTED --> PREPARING : advance
    PREPARING --> OUT_FOR_DELIVERY : advance
    OUT_FOR_DELIVERY --> DELIVERED : advance
    DELIVERED --> [*]

    PLACED --> CANCELLED : POST /cancel
    ACCEPTED --> CANCELLED : POST /cancel
    CANCELLED --> [*]
```

## 2. Transition Rules

| Current State | Allowed Next States | Cancellable? | Precondition |
|---|---|---|---|
| `PLACED` | `ACCEPTED`, `CANCELLED` | Yes | `ACCEPTED` requires parent `restaurant.is_open = true` |
| `ACCEPTED` | `PREPARING`, `CANCELLED` | Yes | Valid owner |
| `PREPARING` | `OUT_FOR_DELIVERY` | No (`409`) | Valid owner |
| `OUT_FOR_DELIVERY` | `DELIVERED` | No (`409`) | Valid owner |
| `DELIVERED` | *(Terminal — none)* | No (`409`) | Cannot move backwards or cancel |
| `CANCELLED` | *(Terminal — none)* | No (`409`) | Cannot advance or re-cancel |

## 3. Audit Trail (`order_events`)

Every status creation and transition writes an immutable `order_events` row containing `order_id`, `previous_status` (`NULL` for `PLACED`), `new_status`, `event_description`, and UTC `created_at`. `GET /api/orders/{order_id}/track` returns events ordered chronologically alongside items, total, ETA, and `is_cancellable`.
