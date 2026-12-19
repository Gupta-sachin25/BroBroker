"""Pydantic models for valuation / market endpoints (mirrored for any client in API_DOCS.md)."""
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class PredictIn(BaseModel):
    """Backward compatible with the legacy /predict body."""
    city: str = Field(min_length=2, max_length=60)
    locality: str = Field(min_length=2, max_length=120)
    sqft: float = Field(gt=100, lt=20000)
    bhk: int = Field(ge=1, le=10)
    asking_price: float = Field(gt=100000, lt=5e9, description="INR, total asking price")
    budget: Optional[float] = Field(None, gt=0, description="INR; buyer's maximum")
    latitude: Optional[float] = Field(None, ge=6, le=37.5)
    longitude: Optional[float] = Field(None, ge=68, le=98)
    resale: int = Field(1, ge=0, le=1)
    under_construction: int = Field(0, ge=0, le=1)
    rera: int = Field(0, ge=0, le=1)
    posted_by: str = "Owner"
    floor: Optional[int] = Field(None, ge=0, le=200)
    total_floors: Optional[int] = Field(None, ge=1, le=200)
    open_sides: Optional[int] = Field(None, ge=1, le=4)
    nearest_hospital_km: Optional[float] = Field(None, ge=0, le=100)
    nearest_park_km: Optional[float] = Field(None, ge=0, le=100)
    planned_development: Literal["None", "Hospital", "Park", "Metro"] = "None"
    planned_distance_km: Optional[float] = Field(None, ge=0, le=100)

    @field_validator("posted_by")
    @classmethod
    def _posted_by(cls, v: str) -> str:
        v = (v or "Owner").strip().title()
        if v not in {"Owner", "Dealer", "Builder"}:
            raise ValueError("posted_by must be Owner, Dealer or Builder")
        return v


class InvestIn(BaseModel):
    price: float = Field(gt=0)
    down_payment_pct: float = Field(20, ge=0, le=100)
    loan_rate_pct: float = Field(8.5, ge=0, le=30)
    tenure_years: int = Field(20, ge=1, le=40)
    stamp_duty_pct: float = 5.0
    registration_pct: float = 1.0
    other_upfront: float = 0
    monthly_rent: Optional[float] = Field(None, ge=0)
    annual_maintenance_pct: float = 1.0
    annual_property_tax: float = 0
    target_gross_yield_pct: float = 3.0
    horizon_years: int = Field(5, ge=1, le=40)
    appreciation_conservative_pct: float = 2.0
    appreciation_base_pct: float = 5.0
    appreciation_optimistic_pct: float = 8.0
