from __future__ import annotations

from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import FireDetection
from app import crud


def _setup_in_memory_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal()


def _seed_data(db):
    # Two days, two districts (mock)
    fires = [
        FireDetection(
            lat=30.9,
            lon=75.8,
            acq_date=date(2025, 12, 20),
            acq_time="0540",
            frp=10.0,
            confidence="high",
            satellite="SNPP",
            source="TEST",
            state="Punjab",
            district="Grid_309_758",
        ),
        FireDetection(
            lat=30.9,
            lon=75.8,
            acq_date=date(2025, 12, 20),
            acq_time="0610",
            frp=20.0,
            confidence="high",
            satellite="SNPP",
            source="TEST",
            state="Punjab",
            district="Grid_309_758",
        ),
        FireDetection(
            lat=29.9,
            lon=76.8,
            acq_date=date(2025, 12, 21),
            acq_time="0700",
            frp=5.0,
            confidence="nominal",
            satellite="NOAA20",
            source="TEST",
            state="Haryana",
            district="Grid_299_768",
        ),
    ]
    db.add_all(fires)
    db.commit()


def test_daily_stats_aggregation():
    db = _setup_in_memory_db()
    _seed_data(db)

    stats = crud.get_daily_stats(
        db,
        start=date(2025, 12, 20),
        end=date(2025, 12, 21),
        state=None,
        min_frp=None,
        confidence=None,
        satellite=None,
    )

    assert len(stats) == 2
    day1 = next(s for s in stats if s.date == date(2025, 12, 20))
    day2 = next(s for s in stats if s.date == date(2025, 12, 21))

    assert day1.fire_count == 2
    assert day1.frp_sum == 30.0
    assert day1.frp_avg == 15.0

    assert day2.fire_count == 1
    assert day2.frp_sum == 5.0
    assert day2.frp_avg == 5.0


def test_district_stats_top():
    db = _setup_in_memory_db()
    _seed_data(db)

    stats = crud.get_district_stats(
        db,
        start=date(2025, 12, 20),
        end=date(2025, 12, 21),
        state=None,
        min_frp=None,
        confidence=None,
        satellite=None,
        top=1,
    )

    assert len(stats) == 1
    top = stats[0]
    assert top.district == "Grid_309_758"
    assert top.fire_count == 2
    assert top.frp_sum == 30.0


