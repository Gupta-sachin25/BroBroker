"""AI property assistant + seller negotiation simulator endpoints."""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from lib.db import db
from lib.rate_limit import RateLimiter
from models.ai import ChatIn, ChatOut, NegotiationPublic, NegotiationReplay, NegotiationStartIn, OfferIn, PropertyContext, SessionOut
from services import assistant as A
from services import llm
from services import negotiation as N
from services.valuation import ValuationError, get_valuation_service

log = logging.getLogger("routers.ai")
router = APIRouter(tags=["ai"])
HISTORY_TURNS = 12
_ai_limit = RateLimiter(max_requests=40, window_seconds=60)


def now():
    return datetime.now(timezone.utc)


# ============================================================ assistant
async def _prepare(req: ChatIn):
    sid = req.session_id or str(uuid.uuid4())
    doc = await db.assistant_sessions.find_one({"id": sid}, {"_id": 0})
    if req.session_id and not doc:
        raise HTTPException(404, "assistant session not found")
    prop = (doc or {}).get("property") or {}
    if req.property:
        prop = {**prop, **req.property.model_dump(exclude_none=True)}
    if not doc:
        await db.assistant_sessions.insert_one({"id": sid, "created_at": now(), "property": prop, "messages": []})
    msgs = (doc or {}).get("messages", [])
    history = [{"role": m["role"], "content": m["content"]} for m in msgs[-HISTORY_TURNS:]]
    grounding = await run_in_threadpool(A.build_grounding, get_valuation_service(), prop, req.message)
    return sid, prop, history, grounding


async def _save(sid, prop, user, reply):
    await db.assistant_sessions.update_one({"id": sid}, {"$set": {"property": prop, "updated_at": now()}, "$push": {"messages": {"$each": [
        {"role": "user", "content": user, "created_at": now()}, {"role": "assistant", "content": reply, "created_at": now()}]}}})


@router.post("/assistant/chat", response_model=ChatOut, dependencies=[Depends(_ai_limit)])
async def assistant_chat(req: ChatIn):
    """Non-streaming answer (JSON). Retrieves backend facts first, then asks the LLM to answer only from them."""
    sid, prop, history, grounding = await _prepare(req)
    try:
        reply = await llm.complete(A.SYSTEM_PROMPT, history, A.compose_user_turn(req.message, grounding), sid)
        reply = A.verify_reply_grounding(reply, grounding)
        model_name = "/".join(llm.provider_model())
    except llm.LLMUnavailable:
        reply, model_name = A.data_only_reply(grounding), "data-only"   # no LLM configured/reachable: still answer from backend data
    await _save(sid, prop, req.message, reply)
    return ChatOut(session_id=sid, reply=reply, grounding=grounding, property=PropertyContext(**prop) if prop else None, model=model_name)


@router.post("/assistant/chat/stream", dependencies=[Depends(_ai_limit)])
async def assistant_chat_stream(req: ChatIn):
    """Server-sent events: {"grounding":...} first, then {"delta": "..."} chunks, then {"done": true, "session_id": ...}."""
    sid, prop, history, grounding = await _prepare(req)

    async def events():
        yield f"data: {json.dumps({'session_id': sid, 'grounding': grounding}, default=str)}\n\n"
        parts = []
        try:
            async for d in llm.stream(A.SYSTEM_PROMPT, history, A.compose_user_turn(req.message, grounding), sid):
                parts.append(d)
                yield f"data: {json.dumps({'delta': d})}\n\n"
            await _save(sid, prop, req.message, "".join(parts))
            yield f"data: {json.dumps({'done': True, 'session_id': sid})}\n\n"
        except llm.LLMUnavailable:
            reply = A.data_only_reply(grounding)
            await _save(sid, prop, req.message, reply)
            yield f"data: {json.dumps({'delta': reply, 'model': 'data-only'})}\n\n"
            yield f"data: {json.dumps({'done': True, 'session_id': sid})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/assistant/sessions/{sid}", response_model=SessionOut)
async def assistant_session(sid: str):
    doc = await db.assistant_sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "assistant session not found")
    return SessionOut(session_id=sid, property=PropertyContext(**doc["property"]) if doc.get("property") else None, messages=doc.get("messages", []))


# ============================================================ negotiation
NEG_SYSTEM = """You play a property SELLER in India in a negotiation practice game. Stay in character: {persona}.
Write ONLY the seller's next message: 1-3 short sentences, natural Indian English, no lists, no stage directions.
You must state the seller price given in DECISION exactly as written (if any). Never mention any minimum, floor or bottom price,
never reveal how low you could go, never invent property facts beyond PROPERTY, never change the numbers."""


def _template(dec: N.Decision, state: dict) -> str:
    p = N.inr(dec.counter)
    msg = {"accept": f"Alright, we have a deal at {N.inr(dec.deal_price or dec.counter)}.",
           "counter": f"I can come down to {p}, but that is a real stretch for me.",
           "hold": f"I'm sorry, that offer is too low. My price stays at {p}.",
           "final_offer": f"This is my final offer: {p}. Take it or leave it.",
           "walk_away": "I don't think we can agree. I'll wait for another buyer."}[dec.action]
    if dec.pressure:
        msg += " Also, another family is visiting tomorrow, so I need an answer soon."
    return msg


async def _seller_message(state: dict, prop: dict, dec: N.Decision, buyer_msg: str, offer: float | None, history: list[dict]) -> tuple[str, str]:
    """LLM writes the words; the decision (numbers) is already fixed. Falls back to a template if the LLM is unavailable."""
    P = N.PERSONALITIES[state["personality"]]
    decision_txt = {"accept": f"ACCEPT the deal at {N.inr(dec.deal_price or dec.counter)}.",
                    "counter": f"COUNTER at {N.inr(dec.counter)} (you are conceding a little).",
                    "hold": f"REFUSE to move; your price stays {N.inr(dec.counter)}. The buyer's offer felt too low.",
                    "final_offer": f"Give a FINAL OFFER of {N.inr(dec.counter)}; you will not go lower.",
                    "walk_away": "END the negotiation politely but firmly; you are not selling at these offers."}[dec.action]
    if dec.pressure:
        decision_txt += " Also mention that another buyer is visiting tomorrow (time pressure)."
    ctx = (f"PROPERTY: {prop.get('bhk')} BHK, {prop.get('sqft')} sq ft in {str(prop.get('locality', '')).title()}, {prop.get('city')}. "
           f"Asking price {N.inr(state['asking_price'])}.\nBUYER OFFER: {N.inr(offer) if offer else 'none'}\nBUYER SAYS: {buyer_msg or '(no message)'}\nDECISION: {decision_txt}")
    try:
        text = await llm.complete(NEG_SYSTEM.format(persona=P["persona"]), history[-8:], ctx)
        floor = state["hidden"]["floor"]
        if N.inr(floor) in text and floor != dec.counter and floor != (dec.deal_price or 0):   # defence in depth: never echo the floor
            raise llm.LLMUnavailable("filtered")
        return text, "llm"
    except llm.LLMUnavailable:
        return _template(dec, state), "template"


def _public(doc: dict) -> NegotiationPublic:
    v = N.public_view(doc["state"])
    return NegotiationPublic(session_id=doc["id"], property=PropertyContext(**doc["property"]), history=doc["history"], created_at=doc["created_at"], **v)


@router.post("/negotiation/sessions", response_model=NegotiationPublic, dependencies=[Depends(_ai_limit)])
async def negotiation_start(req: NegotiationStartIn):
    prop = req.property.model_dump(exclude_none=True)
    if not prop.get("asking_price"):
        raise HTTPException(422, "property.asking_price is required")
    fair = req.fair_price
    if fair is None:
        if not all(prop.get(k) for k in ["city", "locality", "sqft", "bhk"]):
            raise HTTPException(422, "provide fair_price or property city, locality, sqft and bhk so the valuation model can estimate it")
        try:
            est = await run_in_threadpool(get_valuation_service().predict, prop)
        except ValuationError as e:
            raise HTTPException(422, str(e))
        fair = est.get("model_estimate", est["fair_price"])
        prop["city"] = est["locality_context"]["city"]
    try:
        state = N.new_state(float(prop["asking_price"]), float(fair), req.personality, prop.get("budget"))
    except ValueError as e:
        raise HTTPException(422, str(e))
    sid = str(uuid.uuid4())
    dec = N.Decision("counter", state["counter"], None, False, [])
    opening = {"stubborn": f"The price is {N.inr(state['asking_price'])}. It's a quality home and I'm in no rush.",
               "friendly": f"Welcome! I'm asking {N.inr(state['asking_price'])}, but I'm happy to hear your offer.",
               "hurry": f"I'm relocating soon, so I want to close quickly. Asking {N.inr(state['asking_price'])}; make me a serious offer."}[req.personality]
    hist = [{"turn": 0, "buyer_offer": None, "buyer_message": "", "seller_message": opening, "seller_price": dec.counter, "action": "open",
             "coaching": ["Open below the fair estimate and justify your number with comparable listings."], "created_at": now()}]
    doc = {"id": sid, "created_at": now(), "property": prop, "state": state, "history": hist}
    await db.negotiation_sessions.insert_one(doc)
    log.info("negotiation %s started (%s)", sid, req.personality)   # never log hidden state
    return _public(doc)


async def _load(sid: str) -> dict:
    doc = await db.negotiation_sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "negotiation session not found")
    return doc


async def _persist_turn(doc, dec: N.Decision, offer, buyer_msg):
    chat_hist = []
    for h in doc["history"]:
        if h.get("buyer_message") or h.get("buyer_offer"):
            chat_hist.append({"role": "user", "content": f"Offer {N.inr(h['buyer_offer']) if h.get('buyer_offer') else '-'}: {h.get('buyer_message', '')}"})
        chat_hist.append({"role": "assistant", "content": h["seller_message"]})
    text, src = await _seller_message(doc["state"], doc["property"], dec, buyer_msg, offer, chat_hist)
    turn = {"turn": doc["state"]["turn"], "buyer_offer": offer, "buyer_message": buyer_msg, "seller_message": text, "seller_price": dec.counter,
            "action": dec.action, "coaching": dec.coaching, "created_at": now(), "message_source": src}
    doc["history"].append(turn)
    await db.negotiation_sessions.update_one({"id": doc["id"]}, {"$set": {"state": doc["state"], "updated_at": now()}, "$push": {"history": turn}})
    return doc


@router.post("/negotiation/sessions/{sid}/offer", response_model=NegotiationPublic)
async def negotiation_offer(sid: str, req: OfferIn):
    doc = await _load(sid)
    try:
        dec = N.apply_offer(doc["state"], float(req.offer))
    except ValueError as e:
        raise HTTPException(409 if "already" in str(e) else 422, str(e))
    return _public(await _persist_turn(doc, dec, float(req.offer), req.message))


@router.post("/negotiation/sessions/{sid}/accept", response_model=NegotiationPublic)
async def negotiation_accept(sid: str):
    doc = await _load(sid)
    try:
        dec = N.accept_counter(doc["state"])
    except ValueError as e:
        raise HTTPException(409, str(e))
    return _public(await _persist_turn(doc, dec, None, "I accept your price."))


@router.post("/negotiation/sessions/{sid}/walk-away", response_model=NegotiationPublic)
async def negotiation_walk(sid: str):
    doc = await _load(sid)
    if doc["state"]["status"] not in ("open", "final_offer"):
        raise HTTPException(409, f"negotiation is already {doc['state']['status']}")
    N.walk_away(doc["state"])
    turn = {"turn": doc["state"]["turn"], "buyer_offer": None, "buyer_message": "I'm walking away.", "seller_message": "Understood. Good luck with your search.",
            "seller_price": doc["state"]["counter"], "action": "buyer_walked", "coaching": [], "created_at": now()}
    doc["history"].append(turn)
    await db.negotiation_sessions.update_one({"id": sid}, {"$set": {"state": doc["state"]}, "$push": {"history": turn}})
    return _public(doc)


@router.get("/negotiation/sessions/{sid}/replay", response_model=NegotiationReplay)
async def negotiation_replay(sid: str):
    """Round-by-round replay with the coaching shown at each step. Only for finished negotiations (409 while open)."""
    doc = await _load(sid)
    try:
        rep = N.build_replay(doc["state"], doc["history"])
    except ValueError as e:
        raise HTTPException(409, str(e))
    v = N.public_view(doc["state"])
    return NegotiationReplay(session_id=sid, personality=v["personality"], personality_label=v["personality_label"],
                             property=PropertyContext(**doc["property"]), **rep)


@router.get("/negotiation/sessions/{sid}", response_model=NegotiationPublic)
async def negotiation_get(sid: str):
    return _public(await _load(sid))


@router.get("/negotiation/sessions", response_model=list[NegotiationPublic])
async def negotiation_list(limit: int = 20):
    docs = await db.negotiation_sessions.find({}, {"_id": 0}).sort("created_at", -1).to_list(min(max(limit, 1), 100))
    return [_public(d) for d in docs]
