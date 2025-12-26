from __future__ import annotations

from datetime import datetime, date

from sqlalchemy import (
    Column,
    Integer,
    Float,
    String,
    Date,
    DateTime,
    Index,
)

from .database import Base


class FireDetection(Base):
    """
    ORM model for a single VIIRS active fire detection.

    Note: The core schema matches the requested MVP fields, with additional
    helper columns for inferred state and mock district used for aggregation.
    """

    __tablename__ = "fires"

    id: int = Column(Integer, primary_key=True, index=True)

    lat: float = Column(Float, nullable=False)
    lon: float = Column(Float, nullable=False)
    acq_date: date = Column(Date, nullable=False, index=True)
    acq_time: str = Column(String(8), nullable=False)  # HHMM or HH:MM
    frp: float = Column(Float, nullable=False)
    confidence: str = Column(String(16), nullable=False, index=True)
    satellite: str = Column(String(16), nullable=False, index=True)
    source: str = Column(String(16), nullable=False, default="FIRMS")

    # Helper columns (not part of the original MVP schema, but useful)
    state: str | None = Column(String(32), nullable=True)
    district: str | None = Column(String(64), nullable=True)

    created_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )


Index("idx_fires_acq_date", FireDetection.acq_date)
Index("idx_fires_satellite", FireDetection.satellite)
Index("idx_fires_confidence", FireDetection.confidence)


