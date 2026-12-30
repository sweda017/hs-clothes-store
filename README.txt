HS CLOTHES STORE - single file (store + admin + chatbots)
=========================================================
1. Unzip, then double-click index.html (Chrome / Edge / Firefox). No install needed.

CUSTOMER STORE:  index.html
  - browse, search, filter, add to cart, checkout (coupons: WELCOME10, FESTIVE20, WINTER15)
  - teal chat bubble = shopping assistant (order status, sizes, offers, returns)

HOW TO OPEN THE ADMIN BLOCK (dark blue #03045e theme)
  - Click "Admin login" at the top-right (or "Admin" in the footer),
    OR add  #admin  to the end of the page address:  .../index.html#admin
  - Password: admin123   (change ADMIN_PASSWORD at the top of the <script> in index.html)

ADMIN FEATURES
  Dashboard ........ revenue, profit, stock value, low stock, 6-month revenue chart
  Inventory & Stock  full stock list, +/- and +10 buttons, type exact stock, add / edit / delete products
  Orders & Returns . change order status, approve refunds
  Customers ........ spend, orders, last purchase
  Owner Assistant (light-blue chat bubble) answers all 10 question groups
  (Sales, Products, Inventory, Customers, Orders, Profit, Returns, Marketing, Feedback, Business)
  and does jobs when you type commands:
    show dashboard
    add product Denim Vest price 1499 cost 800 stock 30 category Jackets brand Threadly
    set stock of Linen Shirt to 40
    restock 20 Basic Tee
    change price of Basic Tee to 799
    mark order 1010 as Delivered
    process refund for order 1012
    delete product Denim Vest

DATA: demo data (18 products, 230 orders) is created on first open and saved in your
browser (localStorage). "Reset demo data" in the admin sidebar starts it again.
Use the same browser to see the same data. Store and admin share one database,
so a customer order appears in admin instantly and stock drops automatically.
