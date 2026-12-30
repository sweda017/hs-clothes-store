# Admin guide

Open **/admin/** and sign in (demo: `admin` / `admin12345` — change it under *Users*).

* **Products**: add/edit products, upload the photo, set price; sizes & stock are the inline *variants* table (one row per size + colour, unique SKU). Stock is also editable from the *Product variants* list.
* **Customer orders**: filter by status, search by code/phone/name. Select orders → action **Mark as Packed / Shipped / Delivered / Cancelled**. *Shipped* generates a tracking number; *Delivered* opens the 14-day return window.
* **Return requests**: actions *Approve*, *Mark completed*, *Reject*.
* **Conversations**: read-only chat transcripts (every customer and bot message). **Handoff requests**: customers who asked for staff — mark resolved when done.
* **FAQs**: edit the answers the chatbot uses. **Size charts**: edit the sizes used by the size recommender.
* Every list has search, filters and the action **Export selected rows to CSV**.
* Groups **Owner** (full access) and **Staff** (view/change orders, returns, stock, chats) are created by `seed_clothing`. Create a user and assign a group.

Customers place orders through the website or chatbot, so stock stays correct.
