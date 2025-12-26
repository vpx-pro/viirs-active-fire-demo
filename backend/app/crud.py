from __future__ import annotations

from datetime import date
from typing import Iterable, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import FireDetection
from .schemas import DailyStat, DistrictStat
from .config import infer_state, infer_mock_district, PUNJAB, HARYANA


def create_fire_detections(db: Session, detections) -> int:
    """
    Insert a batch of detections into the database.

    Returns the number of inserted rows.
    """
    to_add: list[FireDetection] = []
    for det in detections:
        state = infer_state(det.lat, det.lon)
        district = infer_mock_district(det.lat, det.lon)

        fire = FireDetection(
            lat=det.lat,
            lon=det.lon,
            acq_date=det.acq_date,
            acq_time=det.acq_time,
            frp=det.frp,
            confidence=det.confidence.lower(),
            satellite=det.satellite.upper(),
            source=det.source,
            state=state,
            district=district,
        )
        to_add.append(fire)

    if not to_add:
        return 0

    db.add_all(to_add)
    db.commit()
    return len(to_add)


def delete_fires_in_range(
    db: Session,
    *,
    start: date,
    end: date,
    satellites: list[str],
    source: str | None = None,
) -> int:
    """
    Delete detections in a given date range and satellite set.

    If `source` is provided, only rows from that source are removed.
    If `source` is None, rows from all sources are removed.
    """
    query = db.query(FireDetection).filter(
        FireDetection.acq_date >= start,
        FireDetection.acq_date <= end,
    )
    sat_norm = [s.upper() for s in satellites]
    if sat_norm:
        query = query.filter(FireDetection.satellite.in_(sat_norm))
    if source:
        query = query.filter(FireDetection.source == source)

    deleted = query.delete(synchronize_session=False)
    db.commit()
    return deleted


def _apply_common_filters(
    query,
    start: Optional[date],
    end: Optional[date],
    state: Optional[str],
    min_frp: Optional[float],
    confidence: Optional[str],
    satellite: Optional[str],
):
    if start is not None:
        query = query.where(FireDetection.acq_date >= start)
    if end is not None:
        query = query.where(FireDetection.acq_date <= end)

    if state:
        if state == PUNJAB or state == HARYANA:
            query = query.where(FireDetection.state == state)
        # "Both" or unknown -> no additional filter

    if min_frp is not None:
        query = query.where(FireDetection.frp >= min_frp)

    if confidence:
        query = query.where(FireDetection.confidence == confidence.lower())

    if satellite and satellite.upper() in {"SNPP", "NOAA20"}:
        query = query.where(FireDetection.satellite == satellite.upper())

    return query


def get_fires(
    db: Session,
    *,
    start: Optional[date],
    end: Optional[date],
    state: Optional[str],
    min_frp: Optional[float],
    confidence: Optional[str],
    satellite: Optional[str],
    limit: int,
    offset: int,
):
    """
    Return filtered fire detections and total count.
    """
    base = select(FireDetection)
    base = _apply_common_filters(base, start, end, state, min_frp, confidence, satellite)

    count_stmt = select(func.count()).select_from(base.subquery())
    total = db.execute(count_stmt).scalar_one()

    stmt = base.order_by(
        FireDetection.acq_date.desc(),
        FireDetection.acq_time.desc(),
        FireDetection.id.desc(),
    ).limit(limit).offset(offset)
    items = db.execute(stmt).scalars().all()
    return total, items


def get_daily_stats(
    db: Session,
    *,
    start: Optional[date],
    end: Optional[date],
    state: Optional[str],
    min_frp: Optional[float],
    confidence: Optional[str],
    satellite: Optional[str],
) -> List[DailyStat]:
    """
    Compute aggregated daily stats: fire_count, frp_sum, frp_avg.
    """
    stmt = select(
        FireDetection.acq_date,
        func.count().label("fire_count"),
        func.sum(FireDetection.frp).label("frp_sum"),
        func.avg(FireDetection.frp).label("frp_avg"),
    )
    stmt = _apply_common_filters(stmt, start, end, state, min_frp, confidence, satellite)
    stmt = stmt.group_by(FireDetection.acq_date).order_by(FireDetection.acq_date)

    rows = db.execute(stmt).all()
    return [
        DailyStat(
            date=row.acq_date,
            fire_count=row.fire_count,
            frp_sum=float(row.frp_sum or 0.0),
            frp_avg=float(row.frp_avg or 0.0),
        )
        for row in rows
    ]


def get_district_stats(
    db: Session,
    *,
    start: Optional[date],
    end: Optional[date],
    state: Optional[str],
    min_frp: Optional[float],
    confidence: Optional[str],
    satellite: Optional[str],
    top: int,
) -> List[DistrictStat]:
    """
    Compute aggregated stats by mock district.

    NOTE: This uses a coarse grid-based district proxy; in a future version,
    this can be swapped out for real shapefile-based districts without
    changing the API contract.
    """
    stmt = select(
        FireDetection.district,
        func.count().label("fire_count"),
        func.sum(FireDetection.frp).label("frp_sum"),
    )
    stmt = _apply_common_filters(stmt, start, end, state, min_frp, confidence, satellite)
    stmt = stmt.group_by(FireDetection.district).order_by(func.sum(FireDetection.frp).desc())
    if top > 0:
        stmt = stmt.limit(top)

    rows = db.execute(stmt).all()
    return [
        DistrictStat(
            district=row.district or "Unknown",
            fire_count=row.fire_count,
            frp_sum=float(row.frp_sum or 0.0),
        )
        for row in rows
    ]


