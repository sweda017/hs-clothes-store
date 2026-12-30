# Testing report

| Suite | Command | Result |
|---|---|---|
| Backend (unit + API + chatbot + failure) | `cd backend && python manage.py test clothing` | **57 passed** |
| Frontend (widget + helpers) | `cd frontend && npm test` | **5 passed** |
| Browser walkthrough (Chromium, 1280px and 360px) | scripted | Catalog, chat → add to bag, size finder, bag; no horizontal overflow at 360px |

## Coverage (per the plan)
* **Services**: stock limits, cart merge/total, price snapshot on orders, stock re-check at purchase, size logic (men/women/kids, fit, chest, invalid input), order privacy (code + phone/email), returns (delivered only, 14-day window, duplicates, wrong item).
* **API**: every endpoint with valid and invalid input; rate limiting (429); history persistence.
* **Chatbot script**: 51 sample questions incl. misspellings ("jeens"), unavailable items, out-of-stock sizes, off-topic questions, prompt-injection attempts, privacy failures, multi-step flows (size finder, checkout, tracking, returns).
* **Gemini loop** (fake client): tool call → real DB data returned to the model; invented order codes blocked; `place_order` cannot skip the confirmation step; wrong phone never leaks order data; bad tool arguments handled.
* **Failure tests**: Gemini timeout, invalid API key, too many tool rounds → automatic fallback; empty database.

## Not tested here
Live calls to the Gemini API (no internet route from the build sandbox). The tool-calling loop is tested against a fake client that uses the real `google-genai` types. After adding your key, try a few sample questions to confirm.
