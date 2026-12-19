"""Pydantic models for the AI assistant and the negotiation simulator."""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class PropertyContext(BaseModel):
    city: Optional[str] = None
    locality: Optional[str] = None
    sqft: Optional[float] = Field(None, gt=100, lt=20000)
    bhk: Optional[int] = Field(None, ge=1, le=10)
    asking_price: Optional[float] = Field(None, gt=100000, lt=5e9)
    budget: Optional[float] = Field(None, gt=0)
    latitude: Optional[float] = Field(None, ge=6, le=37.5)
    longitude: Optional[float] = Field(None, ge=68, le=98)
    resale: Optional[int] = Field(None, ge=0, le=1)
    under_construction: Optional[int] = Field(None, ge=0, le=1)
    rera: Optional[int] = Field(None, ge=0, le=1)
    posted_by: Optional[str] = None


class ChatIn(BaseModel):
    session_id: Optional[str] = None
    message: str = Field(min_length=1, max_length=2000)
    property: Optional[PropertyContext] = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class ChatOut(BaseModel):
    session_id: str
    reply: str
    grounding: dict[str, Any]
    property: Optional[PropertyContext] = None
    model: str


class SessionOut(BaseModel):
    session_id: str
    property: Optional[PropertyContext] = None
    messages: list[ChatMessage]


class NegotiationStartIn(BaseModel):
    personality: Literal["stubborn", "friendly", "hurry"]
    property: PropertyContext
    fair_price: Optional[float] = Field(None, gt=100000, description="Optional: if omitted the valuation model is used")


class OfferIn(BaseModel):
    offer: float = Field(gt=0)
    message: str = Field("", max_length=1000)


class NegotiationTurn(BaseModel):
    turn: int
    buyer_offer: Optional[float] = None
    buyer_message: str = ""
    seller_message: str
    seller_price: float
    action: str
    coaching: list[str] = []
    created_at: datetime


class NegotiationPublic(BaseModel):
    session_id: str
    personality: str
    personality_label: str
    property: PropertyContext
    asking_price: float
    fair_price_estimate: float
    current_seller_price: float
    turn: int
    max_turns: int
    status: str
    final_price: Optional[float] = None
    savings_vs_asking: Optional[float] = None
    savings_pct: Optional[float] = None
    result: Optional[dict[str, Any]] = None
    history: list[NegotiationTurn]
    created_at: datetime


class ReplayRound(BaseModel):
    round: int
    action: str
    buyer_offer: Optional[float] = None
    buyer_message: str = ""
    seller_message: str
    seller_price_before: float
    seller_price_after: float
    seller_moved_by: float
    seller_moved_pct_of_asking: float
    buyer_raise: Optional[float] = None
    buyer_raise_pct_of_asking: Optional[float] = None
    offer_vs_asking_pct: Optional[float] = None
    offer_vs_fair_pct: Optional[float] = None
    gap_after: Optional[float] = None
    what_happened: str
    coaching: list[str] = []


class ReplaySummary(BaseModel):
    status: str
    rounds_played: int
    asking_price: float
    fair_price_estimate: float
    opening_offer: Optional[float] = None
    final_price: Optional[float] = None
    savings_vs_asking: Optional[float] = None
    seller_total_concession: float
    seller_total_concession_pct: float
    buyer_total_concession: float
    buyer_total_concession_pct: float
    final_vs_fair_pct: Optional[float] = None
    biggest_seller_move_round: Optional[int] = None
    result: Optional[dict[str, Any]] = None


class ReplayLesson(BaseModel):
    round: int
    tip: str


class NegotiationReplay(BaseModel):
    session_id: str
    personality: str
    personality_label: str
    property: PropertyContext
    rounds: list[ReplayRound]
    summary: ReplaySummary
    lessons: list[ReplayLesson]
