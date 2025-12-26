from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .config import get_settings, PUNJAB, HARYANA, BOTH_STATES
from .database import Base, engine, get_db
from .providers import LocalSampleProvider, FirmsViirsProvider
from . import crud
from .schemas import FireRead, FiresResponse, DailyStat, DistrictStat


settings = get_settings()

# Create tables on startup for MVP
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="VIIRS Active Fire Demo",
    description="MVP dashboard backend for Punjab/Haryana stubble burning monitoring.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    """Simple health check endpoint."""
    return {"status": "ok"}


def _default_dates() -> tuple[date, date]:
    today = date.today()
    start = today - timedelta(days=6)
    return start, today


def _resolve_provider():
    """
    Choose the appropriate provider based on configuration.
    """
    if settings.fire_demo_mode or not settings.firms_api_key:
        return LocalSampleProvider()
    return FirmsViirsProvider()


def _combined_bbox() -> tuple[float, float, float, float]:
    """Return a bounding box that covers both Punjab and Haryana."""
    min_lon_p, min_lat_p, max_lon_p, max_lat_p = settings.punjab_bbox
    min_lon_h, min_lat_h, max_lon_h, max_lat_h = settings.haryana_bbox
    return (
        min(min_lon_p, min_lon_h),
        min(min_lat_p, min_lat_h),
        max(max_lon_p, max_lon_h),
        max(max_lat_p, max_lat_h),
    )


@app.post("/ingest")
async def ingest(
    start: date = Query(..., description="Start date (YYYY-MM-DD)"),
    end: date = Query(..., description="End date (YYYY-MM-DD)"),
    satellite: str = Query(
        "ALL",
        description="SNPP | NOAA20 | ALL",
        regex="^(SNPP|NOAA20|ALL)$",
    ),
    reset: bool = Query(
        True,
        description="If true, delete existing detections for this date range and satellites before inserting.",
    ),
    db: Session = Depends(get_db),
) -> dict:
    """
    Ingest VIIRS active fire detections into the local database.

    In demo mode, this reads from a bundled CSV sample. In live mode,
    it attempts to query the NASA FIRMS API.
    """
    if end < start:
        raise ValueError("end date must be on or after start date")

    sats: list[str]
    if satellite == "ALL":
        sats = ["SNPP", "NOAA20"]
    else:
        sats = [satellite]

    provider = _resolve_provider()
    if reset:
        crud.delete_fires_in_range(
            db,
            start=start,
            end=end,
            satellites=sats,
            source=None,  # clear all sources (SAMPLE and FIRMS) for this window
        )

    detections = await provider.fetch(
        start_date=start,
        end_date=end,
        bbox=_combined_bbox(),
        satellites=sats,
    )
    inserted = crud.create_fire_detections(db, detections)
    return {"inserted": inserted, "mode": "demo" if settings.fire_demo_mode or not settings.firms_api_key else "live"}


@app.get("/fires", response_model=FiresResponse)
def list_fires(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    state: Optional[str] = Query(
        None,
        description="Punjab | Haryana | Both (or omit for no filter)",
    ),
    min_frp: Optional[float] = Query(None, ge=0),
    confidence: Optional[str] = Query(
        None,
        description="low | nominal | high",
    ),
    satellite: Optional[str] = Query(
        None,
        description="SNPP | NOAA20 | ALL",
    ),
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> FiresResponse:
    """
    Return raw fire detections with filtering and pagination.
    """
    if start is None or end is None:
        # Default to last 7 days if dates are not provided
        start, end = _default_dates()

    if satellite == "ALL":
        satellite = None

    total, items = crud.get_fires(
        db,
        start=start,
        end=end,
        state=state,
        min_frp=min_frp,
        confidence=confidence,
        satellite=satellite,
        limit=limit,
        offset=offset,
    )
    return FiresResponse(total=total, items=items)


@app.get("/fires/geojson")
def fires_geojson(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    state: Optional[str] = Query(None),
    min_frp: Optional[float] = Query(None, ge=0),
    confidence: Optional[str] = Query(None),
    satellite: Optional[str] = Query(None),
    limit: int = Query(5000, ge=1, le=20000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    """
    Export filtered detections as a GeoJSON FeatureCollection.
    """
    if start is None or end is None:
        start, end = _default_dates()

    if satellite == "ALL":
        satellite = None

    _total, items = crud.get_fires(
        db,
        start=start,
        end=end,
        state=state,
        min_frp=min_frp,
        confidence=confidence,
        satellite=satellite,
        limit=limit,
        offset=offset,
    )

    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [fire.lon, fire.lat]},
            "properties": {
                "id": fire.id,
                "acq_date": fire.acq_date.isoformat(),
                "acq_time": fire.acq_time,
                "frp": fire.frp,
                "confidence": fire.confidence,
                "satellite": fire.satellite,
                "state": fire.state,
                "district": fire.district,
                "source": fire.source,
            },
        }
        for fire in items
    ]
    return {"type": "FeatureCollection", "features": features}


@app.get("/stats/daily", response_model=list[DailyStat])
def stats_daily(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    state: Optional[str] = Query(None),
    min_frp: Optional[float] = Query(None, ge=0),
    confidence: Optional[str] = Query(None),
    satellite: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> list[DailyStat]:
    """
    Return aggregated stats per day:
    - fire_count
    - frp_sum
    - frp_avg
    """
    if start is None or end is None:
        start, end = _default_dates()

    if satellite == "ALL":
        satellite = None

    return crud.get_daily_stats(
        db,
        start=start,
        end=end,
        state=state,
        min_frp=min_frp,
        confidence=confidence,
        satellite=satellite,
    )


@app.get("/stats/districts", response_model=list[DistrictStat])
def stats_districts(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    state: Optional[str] = Query(None),
    min_frp: Optional[float] = Query(None, ge=0),
    confidence: Optional[str] = Query(None),
    satellite: Optional[str] = Query(None),
    top: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[DistrictStat]:
    """
    Return aggregated stats by (mock) district:
    - fire_count
    - frp_sum
    """
    if start is None or end is None:
        start, end = _default_dates()

    if satellite == "ALL":
        satellite = None

    return crud.get_district_stats(
        db,
        start=start,
        end=end,
        state=state,
        min_frp=min_frp,
        confidence=confidence,
        satellite=satellite,
        top=top,
    )


