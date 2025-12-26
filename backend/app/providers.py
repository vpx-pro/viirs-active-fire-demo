from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, List, Protocol, Tuple

import csv

import httpx

from .config import get_settings


@dataclass
class Detection:
    """
    Lightweight representation of a fire detection returned by providers.
    """

    lat: float
    lon: float
    acq_date: date
    acq_time: str
    frp: float
    confidence: str
    satellite: str
    source: str


class FireProvider(Protocol):
    """
    Provider interface for fetching fire detections.
    """

    async def fetch(
        self,
        start_date: date,
        end_date: date,
        bbox: Tuple[float, float, float, float] | None,
        satellites: List[str],
    ) -> List[Detection]:
        ...


class LocalSampleProvider:
    """
    Provider that loads detections from a bundled CSV file for demo mode.

    The CSV is expected to have columns:
    lat, lon, acq_date, acq_time, frp, confidence, satellite
    """

    def __init__(self) -> None:
        self._data_path = Path(__file__).parent / "data" / "sample_fires.csv"

    async def fetch(
        self,
        start_date: date,
        end_date: date,
        bbox: Tuple[float, float, float, float] | None,
        satellites: List[str],
    ) -> List[Detection]:
        detections: list[Detection] = []
        if not self._data_path.exists():
            return []

        sat_set = {s.upper() for s in satellites}
        with self._data_path.open("r", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    lat = float(row["lat"])
                    lon = float(row["lon"])
                    acq_date_val = datetime.strptime(row["acq_date"], "%Y-%m-%d").date()
                    if acq_date_val < start_date or acq_date_val > end_date:
                        continue
                    if bbox is not None:
                        min_lon, min_lat, max_lon, max_lat = bbox
                        if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
                            continue
                    satellite = row.get("satellite", "SNPP").upper()
                    if sat_set and satellite not in sat_set:
                        continue
                    det = Detection(
                        lat=lat,
                        lon=lon,
                        acq_date=acq_date_val,
                        acq_time=row.get("acq_time", "0000"),
                        frp=float(row["frp"]),
                        confidence=row.get("confidence", "nominal"),
                        satellite=satellite,
                        source="SAMPLE",
                    )
                    detections.append(det)
                except (KeyError, ValueError):
                    # Skip malformed rows in demo dataset
                    continue

        return detections


class FirmsViirsProvider:
    """
    Provider that fetches VIIRS active fire detections from the NASA FIRMS API.

    NOTE: The exact FIRMS API endpoints and parameters may require adjustment
    with a valid API key and up-to-date documentation. This implementation
    keeps the adapter layer stable while allowing internals to evolve.
    """

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.firms_api_key:
            raise ValueError("FIRMS_API_KEY is not configured")
        self.api_key = settings.firms_api_key
        self.base_url = settings.firms_base_url.rstrip("/")

    async def fetch(
        self,
        start_date: date,
        end_date: date,
        bbox: Tuple[float, float, float, float] | None,
        satellites: List[str],
    ) -> List[Detection]:
        # Placeholder implementation using HTTPX.
        # For MVP, we do not rely on live FIRMS availability; demo mode is primary.
        #
        # Here we demonstrate how the call could be wired while keeping
        # the interface clean.
        min_lon, min_lat, max_lon, max_lat = (
            bbox if bbox is not None else (0.0, -90.0, 180.0, 90.0)
        )

        # Map satellites to FIRMS dataset identifiers (approximate)
        dataset_map = {
            "SNPP": "VIIRS_SNPP_NRT",
            "NOAA20": "VIIRS_NOAA20_NRT",
        }
        datasets = [dataset_map[s] for s in satellites if s in dataset_map]
        if not datasets:
            datasets = list(dataset_map.values())

        detections: list[Detection] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for dataset in datasets:
                # NOTE: The URL structure here is illustrative; consult FIRMS docs
                # for exact query parameters.
                url = f"{self.base_url}/api/area/csv/{self.api_key}/{dataset}"
                params = {
                    "bbox": f"{min_lon},{min_lat},{max_lon},{max_lat}",
                    "start": start_date.strftime("%Y-%m-%d"),
                    "end": end_date.strftime("%Y-%m-%d"),
                }
                try:
                    resp = await client.get(url, params=params)
                    resp.raise_for_status()
                except httpx.HTTPError:
                    # For MVP, fail silently and return what we have so far.
                    continue

                text = resp.text
                reader = csv.DictReader(text.splitlines())
                for row in reader:
                    try:
                        lat = float(row["latitude"])
                        lon = float(row["longitude"])
                        acq_date_val = datetime.strptime(row["acq_date"], "%Y-%m-%d").date()
                        acq_time_val = row.get("acq_time", "0000")
                        frp_val = float(row["frp"])
                        confidence_raw = row.get("confidence", "").lower()
                        confidence = _normalize_confidence(confidence_raw)
                        satellite = row.get("satellite", "").upper() or "SNPP"
                        detections.append(
                            Detection(
                                lat=lat,
                                lon=lon,
                                acq_date=acq_date_val,
                                acq_time=acq_time_val,
                                frp=frp_val,
                                confidence=confidence,
                                satellite=satellite,
                                source="FIRMS",
                            )
                        )
                    except (KeyError, ValueError):
                        continue

        return detections


def _normalize_confidence(raw: str) -> str:
    """
    Normalize confidence values to low/nominal/high where possible.
    """
    if not raw:
        return "nominal"
    raw = raw.lower()
    if raw.startswith("l"):
        return "low"
    if raw.startswith("h"):
        return "high"
    if raw.startswith("n"):
        return "nominal"
    try:
        # Numeric scale 0–100: use coarse bands
        val = int(raw)
        if val < 40:
            return "low"
        if val < 80:
            return "nominal"
        return "high"
    except ValueError:
        return "nominal"


