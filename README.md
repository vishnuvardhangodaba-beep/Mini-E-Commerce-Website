# Mini E-Commerce Website

A full-stack Flask and SQLite upgrade of the original HTML/CSS/JavaScript mini shop. Product browsing, filtering, cart and checkout now use persistent database state and customer accounts.

## Features

- Product catalog with search, category filters, sorting, ratings, stock and image fallback
- Account registration, login, profile, hashed passwords and session-based access
- Persistent per-customer cart and wishlist
- Coupons with expiry, minimum subtotal and maximum discount; delivery waived at ₹5,000
- Transactional simulated checkout, unique order IDs, stock checks and order history
- Customer cancellation while an order is still placed; eligible stock restoration
- Admin dashboard for products, stock, categories, customers, orders and sales
- Same-site HTTP-only session cookies, form CSRF tokens, validation and parameterized SQL

## Stack and structure

- Python 3, Flask, SQLite, Werkzeug
- `app.py`: routes, validation, database initialization and seed data
- `templates/`: Flask pages
- `static/style.css`: responsive site styling
- `tests/`: automated route and workflow tests

## Windows PowerShell setup

```powershell
cd "C:\Users\G. vishnu vardhan\OneDrive\Desktop\Ecommerce-Website"
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:SECRET_KEY = "use-a-long-random-value-here"
$env:ADMIN_EMAIL = "admin@example.com"
$env:ADMIN_PASSWORD = "ChangeMe123!"
python app.py
```

Open http://127.0.0.1:5001. The E-Commerce Website binds only to 127.0.0.1:5001, leaving the Code Plagiarism Checker on port 5000 untouched. The database and sample products initialize on first request. Change the admin password environment variable before the first database initialization. The seeded admin is available at the configured email and password. Do not use the sample password for a public deployment.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m py_compile app.py
```

## Screenshots

Add project screenshots here after running the application.

## Future enhancements

External transactional email, inventory audit history, pagination, image upload storage, and production deployment configuration.

## Payment note

Checkout methods are explicitly simulated. The application does not process payments and never requests or stores card numbers or CVV values.
