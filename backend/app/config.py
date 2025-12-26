from __future__ import annotations

from functools import lru_cache
from pydantic import BaseModel
import os

from dotenv import load_dotenv

# Load .env file once at import time so os.getenv picks up values during Settings initialisation.
load_dotenv()


class Settings(BaseModel):
    """Application settings loaded from environment variables."""

    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./fires.db")
    firms_api_key: str | None = os.getenv("FIRMS_API_KEY") or None
    firms_base_url: str = os.getenv("FIRMS_BASE_URL", "https://firms.modaps.eosdis.nasa.gov")
    fire_demo_mode: bool = os.getenv("FIRE_DEMO_MODE", "false").lower() == "true"

    # Punjab and Haryana bounding boxes (approx; [min_lon, min_lat, max_lon, max_lat])
    punjab_bbox: tuple[float, float, float, float] = (73.8, 29.5, 76.9, 32.7)
    haryana_bbox: tuple[float, float, float, float] = (74.3, 27.6, 77.6, 30.9)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


PUNJAB = "Punjab"
HARYANA = "Haryana"
BOTH_STATES = "Both"


def infer_state(lat: float, lon: float, settings: Settings | None = None) -> str | None:
    """
    Infer state (Punjab/Haryana) based on simple bounding boxes.

    Returns the state name, or None if outside both bboxes.
    """
    settings = settings or get_settings()
    min_lon_p, min_lat_p, max_lon_p, max_lat_p = settings.punjab_bbox
    min_lon_h, min_lat_h, max_lon_h, max_lat_h = settings.haryana_bbox

    if min_lon_p <= lon <= max_lon_p and min_lat_p <= lat <= max_lat_p:
        return PUNJAB
    if min_lon_h <= lon <= max_lon_h and min_lat_h <= lat <= max_lat_h:
        return HARYANA
    return None


def infer_mock_district(lat: float, lon: float) -> str:
    """
    Infer a mock "district" using a coarse lat/lon grid.

    This is a placeholder to be replaced with real admin-boundary joins.
    The label is stable so downstream API responses remain compatible.
    """
    lat_bin = int(lat * 10)
    lon_bin = int(lon * 10)
    return f"Grid_{lat_bin}_{lon_bin}"


