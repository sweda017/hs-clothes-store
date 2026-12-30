# Admin block — owner guide

## How to open it
1. Start the store as usual (`start.bat` / `./start.sh`, or the two VS Code terminals in the README).
2. Open the admin block:
   * VS Code development: **http://localhost:5173/admin-panel**
   * Built site (start.bat / start.sh): **http://localhost:8000/admin-panel**
   * Or click **Staff login** in the footer of the shop.
3. Sign in with **admin / admin12345** (demo). Change it: open http://localhost:8000/admin/ → *Users* → admin → set a new password.
   Any Django user with *Staff status* ticked can sign in.

> `/admin-panel` is the new owner area (navy colours). `/admin/` is Django's own technical admin, still available for size charts, users and raw data.

If you ran the earlier version of this project, run **setup.bat / setup.sh** (or `python manage.py migrate` then `python manage.py seed_clothing`) once so the new database fields and demo history are created.

## Pages
| Page | What the owner does |
|---|---|
| **Dashboard** | Revenue, profit, today's sales, orders to ship, open returns, stock health, 30-day revenue chart |
| **Catalog** | **Add product** (name, Men/Women/Kids, type, price, cost price, colour, sizes with stock, photo), edit price/photo/badge, hide or show a product |
| **Stocks** | Every size/colour with live status (In / Low ≤3 / Out), − / + buttons or type an exact number, **Add stock or a new size**, **Export Stock CSV** |
| **Orders** | Filter by status, move *packed → shipped → delivered*, cancel (stock goes back) |
| **Returns & FAQs** | Approve / complete / reject returns and exchanges, edit the FAQs the customer chatbot uses, resolve staff-handoff requests |
| **Offers** | Create discount / coupon campaigns and pause them |

Everything is saved in the same database as the shop, so the website and customer chatbot update instantly.
Set a **cost price** on each product so profit, margin and loss reports are correct.

## AI Admin Assistant (round icon, bottom-right)
Works **offline** (built-in engine) and gets smarter with Gemini: put your key in `backend/.env` → `GEMINI_API_KEY=...` and restart.
Gemini only chooses the right tool and words the answer; every number comes from the database.

**Questions it answers (103 topics, click *Questions* in the chat to browse them all):**
Sales · Products · Inventory · Customers · Orders · Profitability · Returns & refunds · Marketing & discounts · Customer feedback · Business performance
— e.g. “What is the total sales revenue?”, “Which products need restocking?”, “Which product has the highest return rate?”, “Give me a complete business performance summary.”

**Things you can tell it to do:**
* `show dashboard`  ·  `stock list`
* `add product name: Green Kurta, category: Women, type: Kurtas, price: 1199, cost: 600, colour: Green, sizes: S:5 M:10 L:8`
* `set stock Black Casual Dress size M to 20`  ·  `restock 10 Blue Denim Jeans size 32`
* `update price of Grey Cotton T-Shirt to 649`  ·  `update cost of Grey Cotton T-Shirt to 300`
* `mark order HS-8492 delivered`  ·  `cancel order HS-1234` (asks you to confirm)
* `approve RR-1234`  ·  `create coupon FESTIVE 15%`
* `hide product Navy Pleated Midi Skirt` (asks you to confirm)

With Gemini on you can just talk normally (“we got 15 more medium black dresses today”) and it asks for anything missing.

## Notes
* Demo data: ~3 months of sample orders, reviews, returns and offers are loaded so the dashboard and reports are not empty. To start with a clean shop, reset the PostgreSQL database volume with `docker compose down -v`, run `docker compose up -d`, then run `python manage.py migrate` and add your own products (skip `seed_clothing`).
* Customer **age** and **city** reports need those fields filled on the customer (Django admin → Customers); the demo customers have them.
* Conversion rate for campaigns cannot be measured without visitor tracking; the bot says so and shows orders per campaign instead.
