VIIRS Active Fire Demo Dashboard (Punjab/Haryana)
=================================================

This repository contains an MVP dashboard for monitoring stubble burning using NASA FIRMS VIIRS active fire detections, with a focus on Punjab and Haryana (India).

The system consists of:

- **Backend**: FastAPI + SQLAlchemy + SQLite
- **Frontend**: React + Vite + TypeScript + Leaflet/Recharts

The app supports:

- Ingesting VIIRS active fire detections (real FIRMS API or local sample data in demo mode)
- Storing detections in a local SQLite database
- Serving APIs for raw detections and aggregated statistics
- A single-page dashboard with map, filters, charts, and a "Top 10 districts" table

---

Folder Structure
----------------

- `backend/` – FastAPI application, database models, ingestion logic, sample data, tests
- `frontend/` – React + Vite + TypeScript dashboard UI
- `.env.example` – Environment variable template for backend and frontend

---

Quick Start
-----------

### 1. Clone and set up environment

```bash
cd /Users/vipulpandey/projects/dashboards/fire_dashboard
cp .env.example .env
```

Edit `.env` as needed (see **Environment Variables** below).

### 2. Backend (FastAPI)

Create and activate a Python 3.10+ virtual environment, then:

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The backend will be available at `http://127.0.0.1:8000`.

### 3. Frontend (Vite + React)

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at `http://127.0.0.1:5173` (default Vite port).

---

Environment Variables
---------------------

Copy `.env.example` to `.env` and adjust:

- **Backend**
  - `FIRMS_API_KEY` – NASA FIRMS API key (optional; if missing, app runs in **demo mode** using bundled sample data).
  - `DATABASE_URL` – SQLAlchemy database URL, e.g. `sqlite:///./fires.db` (default).
  - `FIRMS_BASE_URL` – Base URL for FIRMS API (optional override).
  - `FIRE_DEMO_MODE` – Set to `true` to force demo mode even if `FIRMS_API_KEY` is set.

- **Frontend**
  - `VITE_API_BASE_URL` – Base URL of the backend API (default: `http://127.0.0.1:8000`).
  - `VITE_MAPBOX_TOKEN` – Mapbox access token (optional; if missing, the map falls back to open-source tiles).

---

Modes of Operation
------------------

### a) Demo Mode (no FIRMS key)

1. Ensure `FIRMS_API_KEY` is **unset** or `FIRE_DEMO_MODE=true` in `.env`.
2. Start the backend, which will use the **LocalSampleProvider** and load data from a bundled sample dataset.
3. Use the dashboard normally; the API contract is the same as in live mode.

### b) Live Mode (FIRMS key + Map token)

1. Set `FIRMS_API_KEY` in `.env` with a valid NASA FIRMS API key.
2. Optionally set `VITE_MAPBOX_TOKEN` for Mapbox-backed tiles in the frontend map.
3. Start backend and frontend as above.
4. Use the `/ingest` endpoint (via UI or curl) to fetch data for a date range and store it in the local database.

---

API Overview (Backend)
----------------------

FastAPI endpoints:

- `GET /health` – Health check.
- `POST /ingest?start=YYYY-MM-DD&end=YYYY-MM-DD&satellite=SNPP|NOAA20|ALL` – Ingest VIIRS active fires from FIRMS (or sample provider).
- `GET /fires` – Raw detections with filters and pagination.
- `GET /stats/daily` – Aggregated stats per day (fire count, FRP sum, FRP average).
- `GET /stats/districts` – Aggregated stats by (mock) district (fire count, FRP sum).
- `GET /fires/geojson` – Export current filtered detections as GeoJSON.

See `backend/` docs and OpenAPI schema (`/docs`) for full parameter details.

---

Next Steps (Upgrading the MVP)
------------------------------

- **District join with real shapefiles**
  - Replace the mock grid-based `district` assignment with a spatial join against official district polygons (e.g., GADM/Survey of India shapefiles).
  - Introduce a separate `districts` table and store geometries (as WKT/GeoJSON in SQLite initially, or native geometry in PostGIS later).
  - At ingest time, run a point-in-polygon lookup (or precomputed geohash-to-district map) and persist the real district name and codes.
  - Update `/stats/districts` to group by real district identifiers while keeping the same response shape.

- **SQLite → PostGIS migration**
  - Introduce a `POSTGRES_URL` / `POSTGIS_URL` configuration and a second SQLAlchemy engine targeting PostGIS.
  - Migrate the `fires` table schema to use PostGIS `geometry(Point, SRID)` for locations, and add spatial indexes.
  - Refactor spatial queries (e.g., state/district filtering, custom AOI bounding boxes) to use PostGIS functions such as `ST_Within` and `ST_Intersects`.
  - Provide a small migration script (or Alembic config) to move historical data from SQLite to PostGIS and verify aggregates match.

