import datetime as dt
from typing import Optional, List

from pydantic import BaseModel, Field


class FireBase(BaseModel):
    lat: float
    lon: float
    acq_date: dt.date
    acq_time: str
    frp: float
    confidence: str
    satellite: str
    source: str
    state: Optional[str] = None
    district: Optional[str] = None


class FireRead(FireBase):
    id: int
    created_at: dt.datetime

    class Config:
        from_attributes = True


class DailyStat(BaseModel):
    date: dt.date = Field(..., description="Acquisition date")
    fire_count: int
    frp_sum: float
    frp_avg: float


class DistrictStat(BaseModel):
    district: str
    fire_count: int
    frp_sum: float


class FiresResponse(BaseModel):
    total: int
    items: List[FireRead]


