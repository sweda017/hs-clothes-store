# HS Clothes Store · Chennai — AI Chatbot Website (Part B)

A complete clothing e-commerce website with an AI shopping chatbot, built from the Vetri Technology Solutions
plan (Part B) and your supplied design.

* **Website** (React + Vite + Tailwind): Catalog · Product & AI Size Finder · Bag & Order Tracking · Returns & FAQs
* **Chatbot**: a round icon in the **bottom-right corner** that opens the chat window
* **Admin block** (NEW, navy `#03045e` colours): owner login, Dashboard, Catalog (add products), Stocks, Orders, Returns & FAQs, Offers, and an **AI Admin Assistant** that answers 100+ business questions and does shop jobs — see [docs/ADMIN_PANEL.md](docs/ADMIN_PANEL.md)
* **Backend** (Django 5 + Django REST Framework): all application data stored in PostgreSQL
* **AI**: Gemini does the understanding and friendly wording; **Django + the database are the source of truth**
  (Gemini can never invent prices, stock or order status)
* **Brand**: HS Clothes Store, Chennai, Tamil Nadu · currency INR (₹)

---

## 1. Run it in VS Code (recommended for the updated chatbot)

You need **Python 3.10+** (https://www.python.org/downloads/) and **Node.js 18+** (https://nodejs.org/). Open the extracted project folder in VS Code.

**Terminal 1 — Django backend** (Windows PowerShell):
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_clothing
python manage.py runserver
```

**Terminal 2 — React frontend**:
```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. Keep both terminals running. The Vite frontend is the source version containing the latest chatbot controls. To refresh the standalone Django-served frontend on port 8000, run `npm run build` from `frontend` first.

**Mac / Linux** — use the same two-terminal approach, with `source .venv/bin/activate` in the backend terminal instead of the Windows activation command. In the second terminal, run `cd frontend && npm install && npm run dev`.

For a backend-only quick check, the built-in Django server is available at `http://localhost:8000`; use the Vite URL above to see the updated React chatbot controls while developing.

| What | Where |
|---|---|
| Website + chatbot (VS Code development) | http://localhost:5173 |
| Django backend / API | http://localhost:8000 |
| **Admin block (owner)** | http://localhost:5173/admin-panel (or http://localhost:8000/admin-panel) — user **admin**, password **admin12345** |
| Django admin (advanced) | http://localhost:8000/admin/ — user **admin**, password **admin12345** (change it!) |
| API | http://localhost:8000/api/clothing/products/ |

**Demo data to try:** order `HS-8492` (shipped) and `HS-7310` (delivered), both with phone `9876543210`.

## 2. Turn on Gemini AI (optional)

Without a key the chatbot runs in **offline mode** (built-in rules using the same database tools), so everything works.
To use Gemini:
1. Create a free key at https://aistudio.google.com/apikey
2. Open `backend/.env` and set `GEMINI_API_KEY=your_key`
3. Restart the server.

`GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`. The PDF's `gemini-2.5-flash` was retired on 1 Dec 2026, so check
AI Studio for the current model name if Google renames it again. If Gemini errors or times out, the chatbot automatically
falls back to offline mode, so customers never see a crash.

## 3. Developer mode (edit the React site)

Needs **Node 18+**.
```bash
# terminal 1
cd backend && source .venv/bin/activate && python manage.py runserver
# terminal 2
cd frontend && npm install && npm run dev      # http://localhost:5173 (proxies /api to Django)
```
Rebuild the production site into `backend/frontend_dist` with `npm run build`. Frontend tests: `npm test`.

## 4. PostgreSQL database

This version uses PostgreSQL as its default database (SQLite is no longer the default). The included `docker-compose.yml` starts PostgreSQL 16 with a persistent Docker volume:
```powershell
# From the project root
docker compose up -d
docker compose ps
```
The default `backend/.env.example` connection is already configured for this local database. If you use a hosted PostgreSQL service, replace `DATABASE_URL` in `backend/.env` with its connection URL. Then run `python manage.py migrate` and `python manage.py seed_clothing` from the backend folder.

To stop PostgreSQL without deleting data: `docker compose stop`. To permanently delete the local database and its data: `docker compose down -v`.

## 5. Tests
```bash
cd backend && python manage.py test clothing      # 57 tests
cd frontend && npm test                           # 5 tests
```
See `docs/TESTING_REPORT.md`.

## 6. Deploy to Render
Push the folder to GitHub, then Render → **New → Blueprint** and pick the repo (uses `render.yaml`).
Add `GEMINI_API_KEY` in the dashboard and set `ALLOWED_HOSTS` / `CORS_ALLOWED_ORIGINS` to your domain.
Create your admin: Render shell → `python manage.py createsuperuser`.
Product photos are copied from `backend/seed_data/images`; for photos uploaded in admin on Render use a persistent disk or cloud storage.

## 7. Replace the sample content
* **Product images**: the Black Casual Dress uses the photo from your design; the other 12 products and the front-page
  banner are **illustrations generated for this project** (the design file contained only that one photo). Replace them by
  uploading real photos per product in **Admin → Products**, or overwrite the files in `backend/seed_data/images/`
  (same file names) and run `python manage.py seed_clothing`.
* **Store details**: the address, phone and email are placeholders — edit `backend/clothing/constants.py`, the footer in
  `frontend/src/components/layout/Layout.jsx` (then `npm run build`), and the FAQs in Admin → FAQs.
* **Products, prices, stock, sizes**: Admin → Products / Variants (stock is per size + colour).

## Folder structure
```
hs-clothes-store/
├── backend/
│   ├── config/            settings, urls
│   ├── core/              shared: models, gemini_client.py (tool loop), prompts.py, utils.py (rate limit, phone checks)
│   ├── clothing/          Project B
│   │   ├── models.py      all tables from the PDF (+ HandoffRequest)
│   │   ├── tools.py       Gemini tools (search_products, recommend_size, add_to_cart, place_order, ...)
│   │   ├── services/      catalogue, cart, sizing, orders, returns, faq
│   │   ├── engine.py      offline/fallback chat engine (same tools)
│   │   ├── chat.py        chat orchestrator: Gemini -> fallback, history, guards
│   │   └── views.py urls.py admin.py tests/
│   ├── seed_data/         images + make_images.py (illustration generator)
│   └── frontend_dist/     built website (served by Django)
├── frontend/src/          components/chat, pages, api/chatApi.js, hooks/useChat.jsx, config/clothing.config.js
├── docs/                  API.md, ADMIN_GUIDE.md, TESTING_REPORT.md
└── render.yaml  setup.sh/.bat  start.sh/.bat
```


## Chatbot updates

- The admin chatbot has a **Files** attachment button for text, CSV, JSON, Markdown and log files (up to 18 KB). The file text is included with the question and saved in admin chat history until that chat history is cleared.
- Admin product-price ranking (cheapest / most expensive) reads active catalogue prices from PostgreSQL. Best-selling product reports use recorded order lines.
- Product search supports category, colour, size, stock and INR price filters, plus cheapest/most-expensive sorting and up to 100 results when asked for all products.
- Product detail answers use the product description and live variant stock in the database. Original/list price and discount answers are only possible if those fields are added to the product model; the current catalogue does not store them.
- Store answers use the configured `STORE` values and active `BusinessFAQ` records. Update `backend/clothing/constants.py` and the FAQs in Django admin/seed data with your real address, contact details, hours and policies before publishing.
- The chatbot header has a **Clear** button. It deletes that session's chat messages and resets the conversation flow, but intentionally keeps the shopping cart and orders. **Staff** still requests a human handoff.
