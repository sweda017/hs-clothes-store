# API reference — `/api/clothing/`

All responses are JSON. Errors look like `{"error": "message", "code": "..."}`. The browser keeps a `session_id`
(UUID in localStorage) that ties the chat, the bag and the chat history together.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/chat/` | `{session_id, message}` → `{reply, cards, quick_replies, cart, source}`. `source` is `gemini` or `rules`. 429 when rate-limited; message max 500 chars |
| GET | `/chat/history/?session_id=` | Saved messages (with cards) + current cart |
| GET | `/info/` | Store details |
| GET | `/categories/` | Men / Women / Kids tree |
| GET | `/products/?q=&category=&colour=&size=&min_price=&max_price=&in_stock=true&limit=` | Search & filter |
| GET | `/products/{id}/` | Detail with variants, live stock, size chart |
| GET | `/products/recommendations/?product_id=` | Similar / popular items |
| POST | `/size-recommendation/` | `{category, height_cm, weight_kg, chest_cm?, fit_preference?, product_id?}` → size |
| GET | `/cart/?session_id=` | View bag |
| POST | `/cart/items/` | `{session_id, product_id, size, quantity}` (or `variant_id`) |
| PATCH | `/cart/items/{id}/` | `{session_id, quantity}` (0 removes) |
| DELETE | `/cart/items/{id}/?session_id=` | Remove |
| POST | `/orders/` | `{session_id, name, phone, email?, address}` → order (pay on delivery) |
| GET | `/orders/{code}/?phone=` or `?email=` | Status & tracking. **Code + phone/email required** (403 otherwise) |
| POST | `/returns/` | `{reference_code, phone, item, request_type: return or exchange, reason}` — delivered orders, 14-day window |
| GET | `/policies/returns/` | Return & exchange policy |
| GET | `/faqs/` | FAQs |
| POST | `/handoff/` | `{session_id, reason}` → staff handoff code |
| — | `/admin/` | Django admin |

## Gemini tools (`clothing/tools.py`)
`search_products`, `get_product_details`, `recommend_size`, `add_to_cart`, `view_cart`, `remove_from_cart`,
`place_order` (two-step: preview, then `confirmed=true`), `get_order_status`, `get_return_policy`,
`create_return_request`, `get_faq`, `request_staff`.

## Admin API (`/api/clothing/admin/…`)
Sign in with `POST /admin/login/ {username, password}` (staff user) → `{token}`; send `Authorization: Bearer <token>` (valid 12 h).
`GET /admin/dashboard/` · `GET|POST /admin/products/` · `PATCH|DELETE /admin/products/<id>/` · `POST /admin/products/<id>/variants/` · `PATCH /admin/variants/<id>/ {quantity|delta}` ·
`GET /admin/stocks/` · `GET /admin/stocks/export/` · `GET /admin/orders/` · `PATCH /admin/orders/<code>/ {status}` · `GET /admin/returns/` · `PATCH /admin/returns/<code>/ {status}` ·
`GET|POST /admin/faqs/` · `PATCH|DELETE /admin/faqs/<id>/` · `GET /admin/handoffs/` · `GET|POST /admin/campaigns/` · `GET /admin/questions/` · `POST /admin/chat/ {session_id, message}`
