"""Accounts, saved estimates, alert preferences and the home-buying checklist (MongoDB)."""
from __future__ import annotations

import logging
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator

from lib.db import db
from models.valuation import PredictIn
from services.valuation import ValuationError, get_valuation_service

log = logging.getLogger("routers.accounts")
router = APIRouter(tags=["accounts"])
bearer = HTTPBearer(auto_error=False)
JWT_SECRET = os.environ.get("JWT_SECRET") or secrets.token_hex(32)
if not os.environ.get("JWT_SECRET"):
    log.warning("JWT_SECRET is not set: using a random secret, so logins reset on every restart. Set JWT_SECRET in the environment.")
TOKEN_DAYS = 7
CHECKLIST_ITEMS = [
    "rera_registration", "sanctioned_plan", "completion_certificate", "lawyer_title_review", "encumbrance_certificate", "litigation_check",
    "property_tax_utility_dues", "sale_agreement_review", "loan_mortgage_release",
    "doc_sale_deed", "doc_property_tax_receipts", "doc_building_plan", "doc_rera_details", "doc_encumbrance_certificate",
    "doc_noc_society_dues", "doc_loan_release_papers", "doc_identity_authority",
]
ALERT_KEYS = ["estimate_change_5pct", "new_comparables", "monthly_summary"]


def now():
    return datetime.now(timezone.utc)


class Creds(BaseModel):
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8, max_length=72)
    name: Optional[str] = Field(None, max_length=80)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = v.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("invalid email")
        return v


def _token(uid: str) -> str:
    return jwt.encode({"sub": uid, "exp": now() + timedelta(days=TOKEN_DAYS)}, JWT_SECRET, algorithm="HS256")


async def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    if not cred:
        raise HTTPException(401, "Login required")
    try:
        uid = jwt.decode(cred.credentials, JWT_SECRET, algorithms=["HS256"])["sub"]
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    u = await db.users.find_one({"id": uid}, {"_id": 0, "password_hash": 0})
    if not u:
        raise HTTPException(401, "Unknown user")
    return u


@router.post("/auth/register")
async def register(c: Creds):
    if await db.users.find_one({"email": c.email}):
        raise HTTPException(409, "An account with this email already exists")
    uid = str(uuid.uuid4())
    h = await run_in_threadpool(lambda: bcrypt.hashpw(c.password.encode(), bcrypt.gensalt()).decode())
    await db.users.insert_one({"id": uid, "email": c.email, "name": c.name, "password_hash": h, "created_at": now(),
                               "alerts": {k: False for k in ALERT_KEYS}})
    return {"token": _token(uid), "user": {"id": uid, "email": c.email, "name": c.name}}


@router.post("/auth/login")
async def login(c: Creds):
    u = await db.users.find_one({"email": c.email})
    ok = bool(u) and await run_in_threadpool(lambda: bcrypt.checkpw(c.password.encode(), u["password_hash"].encode()))
    if not ok:
        raise HTTPException(401, "Wrong email or password")
    return {"token": _token(u["id"]), "user": {"id": u["id"], "email": u["email"], "name": u.get("name")}}


@router.get("/me")
async def me(user: dict = Depends(current_user)):
    return {"id": user["id"], "email": user["email"], "name": user.get("name")}


class SaveIn(BaseModel):
    inputs: PredictIn
    label: Optional[str] = Field(None, max_length=120)


@router.post("/saved")
async def save(req: SaveIn, user: dict = Depends(current_user)):
    try:
        res = await run_in_threadpool(get_valuation_service().predict, req.inputs.model_dump())
    except ValuationError as e:
        raise HTTPException(422, str(e))
    doc = {"id": str(uuid.uuid4()), "user_id": user["id"], "label": req.label, "inputs": req.inputs.model_dump(), "result": res,
           "model_version": res["model_version"], "created_at": now(), "checklist": {}}
    await db.saved_properties.insert_one(doc)
    doc.pop("_id", None)
    return doc


@router.get("/saved")
async def list_saved(user: dict = Depends(current_user)):
    return await db.saved_properties.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(200)


@router.delete("/saved/{sid}")
async def delete_saved(sid: str, user: dict = Depends(current_user)):
    r = await db.saved_properties.delete_one({"id": sid, "user_id": user["id"]})
    if not r.deleted_count:
        raise HTTPException(404, "Saved property not found")
    return {"deleted": sid}


@router.get("/alerts")
async def get_alerts(user: dict = Depends(current_user)):
    return {"alerts": {k: bool(user.get("alerts", {}).get(k)) for k in ALERT_KEYS},
            "note": "Alerts are preferences only. They are sent when new data is loaded; BrokerZero does not have live listing feeds."}


class AlertsIn(BaseModel):
    estimate_change_5pct: bool = False
    new_comparables: bool = False
    monthly_summary: bool = False


@router.put("/alerts")
async def put_alerts(a: AlertsIn, user: dict = Depends(current_user)):
    await db.users.update_one({"id": user["id"]}, {"$set": {"alerts": a.model_dump()}})
    return {"alerts": a.model_dump()}


async def _owned(sid: str, user: dict) -> dict:
    d = await db.saved_properties.find_one({"id": sid, "user_id": user["id"]}, {"_id": 0})
    if not d:
        raise HTTPException(404, "Saved property not found")
    return d


@router.get("/checklist/{sid}")
async def get_checklist(sid: str, user: dict = Depends(current_user)):
    d = await _owned(sid, user)
    items = {k: bool(d.get("checklist", {}).get(k)) for k in CHECKLIST_ITEMS}
    return {"saved_id": sid, "items": items, "done": sum(items.values()), "total": len(items),
            "disclaimer": "Checklist items are reminders. BrokerZero does not verify title, RERA status or legal clearance."}


class ChecklistIn(BaseModel):
    items: dict[str, bool]


@router.put("/checklist/{sid}")
async def put_checklist(sid: str, body: ChecklistIn, user: dict = Depends(current_user)):
    d = await _owned(sid, user)
    bad = [k for k in body.items if k not in CHECKLIST_ITEMS]
    if bad:
        raise HTTPException(422, f"Unknown checklist items: {bad}")
    merged = {**d.get("checklist", {}), **body.items}
    await db.saved_properties.update_one({"id": sid, "user_id": user["id"]}, {"$set": {"checklist": merged}})
    return await get_checklist(sid, user)
