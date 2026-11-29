# Brew & Bloom (`cafe-maktoob-backend`)

FastAPI + SQLAlchemy backend for the **Brew & Bloom** React/Vite frontend (`cafe-maktoob-frontend`).

## Endpoints

All API routes are prefixed with `/api`:

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Health check (`{"status": "ok"}`) |
| `GET` | `/api/menu` | List available menu items (`coffee`, `cold_brews`, `pastries`, `breakfast`) |
| `GET` | `/api/todays-special` | List active specials (featured item returned at index `0`) |
| `GET` | `/api/gallery` | List gallery images ordered for masonry display |
| `POST` | `/api/contact` | Save contact form submission (`name`, `email`, `message`) |
| `POST` | `/api/newsletter` | Subscribe an email to Coffee Club (`409` on duplicate) |
| `POST` | `/api/orders` | Create a pickup/delivery order with server-verified pricing |
| `GET` | `/api/orders/{order_id}` | Retrieve order confirmation details |

Interactive API docs are available at `/docs` once running.

## Local Development

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements-dev.txt
uvicorn main:app --host 0.0.0.0 --port 5000 --reload
```

On startup, SQLite (`brew_and_bloom.db`) tables are created and seeded automatically if empty.

## Running Tests

```bash
pytest
```

## Deploying on Render

This repository includes a [`render.yaml`](render.yaml) Blueprint defining both the Web Service and a managed PostgreSQL database:

- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/api/health`
- **Environment Variables:**
  - `DATABASE_URL` — PostgreSQL connection string from Render Postgres
  - `CORS_ORIGINS` — comma-separated allowed origins (include your Cloudflare production domain and `http://localhost:5173`)
  - `CORS_ORIGIN_REGEX` — optional regex (defaults to `https://.*\.pages\.dev`)

After deploying to Render, set `VITE_API_URL=https://<your-render-service>.onrender.com/api` in Cloudflare Pages build environment variables and redeploy the frontend.

