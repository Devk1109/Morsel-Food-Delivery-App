# Morsel

Morsel is a demo food delivery app for browsing sample Bengaluru restaurants, checking delivery availability, and placing simulated orders.

## Project layout

- `frontend/` contains the React storefront, cart, checkout, and order history.
- `backend/` contains Django settings, API views, catalog access, order rules, and database migrations.
- `compose.yaml` starts the two databases for development. The root Vercel configuration builds and serves both parts as one deployment.

## Stack and data flow

- **React and Vite** render the storefront. The cart and selected area are stored in the browser.
- **Django** serves the storefront and JSON API from one origin. Views handle HTTP and sessions, the order service owns checkout rules, and Django ORM persists orders.
- **MongoDB** stores one document per restaurant, including embedded menu items with stable IDs. The catalog can add optional item fields such as availability or dietary details.
- **PostgreSQL** stores orders. Django calculates prices from the catalog, then persists a snapshot of the items, unit prices, and delivery fee in a SQL transaction. A unique constraint prevents duplicate order creation when the same request ID is retried. Checkout reads MongoDB and writes PostgreSQL, so it requires no transaction spanning the two stores.

## LLD mapping

| Reference | Morsel |
| --- | --- |
| Orchestrator and Order Manager | Django order service coordinates checkout and persists through the ORM |
| Restaurant Manager and composed MenuItem | MongoDB repository with embedded menu items and stable IDs |
| User and Cart | Signed guest session and a single-restaurant cart in React |
| Now and Scheduled Order Factory | Checkout policies construct the scheduling fields and validate the requested time |
| Delivery and Pickup Order | A shared order model stores fulfillment type, scheduling, fees, and pickup details |
| Payment Strategy | UPI, card, and net-banking simulation strategies record a receipt |
| Notification Service | In-app confirmation after the SQL commit, also accessible from order history |

Scheduled requests record the intended time. Demo orders have no background dispatch, external notification, or payment provider.

## Run locally

Use Python 3.12, Node.js 20.19+ or 22.12+, and Docker Compose.

```sh
docker compose up -d --wait
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
npm --prefix frontend ci

export DATABASE_URL=postgresql://morsel:morsel-local@127.0.0.1:5432/morsel
export MONGODB_URI=mongodb://127.0.0.1:27017
python backend/manage.py migrate
python backend/manage.py seed_catalog
npm --prefix frontend run build
python backend/manage.py runserver
```

Open http://127.0.0.1:8000. For hot reload, run `npm --prefix frontend run dev` in a second terminal and use the URL Vite prints. On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` and set variables with `$env:DATABASE_URL = "…"` and `$env:MONGODB_URI = "…"`.

For a quick local demo, leave the database variables unset, skip Docker and `seed_catalog`, and run the same setup. Django uses SQLite for orders and the bundled sample catalog. Production on Vercel requires both databases.

## API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/catalog/` | Load the catalog and initialize a signed guest session and CSRF token |
| GET | `/api/orders/` | Read recent orders for the current guest session |
| POST | `/api/orders/` | Validate the address and item quantities, calculate pricing, and create a demo order |

Use a sample address. The app validates it without persisting the address. It simulates payments and dispatch. Order history is tied to the signed session cookie.

## Deploy on Vercel

Import this repository using the Django framework preset. Set `DJANGO_SECRET_KEY` to a strong random value, `DATABASE_URL` to a persistent PostgreSQL connection URL, and `MONGODB_URI` to a MongoDB connection URI. `MONGODB_DATABASE` defaults to `morsel`. Keep credentials in environment variables. For a custom domain, add its hostname to `DJANGO_ALLOWED_HOSTS` and its HTTPS origin to `DJANGO_CSRF_TRUSTED_ORIGINS`.

Run `python backend/manage.py migrate` and `python backend/manage.py seed_catalog` once against the hosted databases before accepting demo orders. Seed inserts preserve existing menu edits. The Vercel Django build configuration compiles React and serves its static assets under `/static/`.

## Verify

```sh
python backend/manage.py test
npm --prefix frontend run build
```
