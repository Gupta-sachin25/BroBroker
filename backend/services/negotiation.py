"""Deterministic seller negotiation engine.

All money logic (hidden floor, counter-offers, acceptance, savings, score) is computed here.
The LLM only writes the seller's words, and it never receives the hidden floor, so it cannot leak it.
`public_view()` is the ONLY representation that may leave the backend.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

PERSONALITIES = {
    "stubborn": {"label": "Stubborn seller", "d_max": 0.06, "rate": 0.25, "patience": 8, "lowball": 0.85, "max_lowballs": 2, "accept_gap": 0.010,
                 "persona": "a stubborn, proud owner who believes the flat is worth every rupee, concedes slowly and dislikes low offers"},
    "friendly": {"label": "Friendly seller", "d_max": 0.11, "rate": 0.45, "patience": 10, "lowball": 0.75, "max_lowballs": 3, "accept_gap": 0.020,
                 "persona": "a warm, reasonable family seller who wants a fair deal and a good buyer, polite and open to discussion"},
    "hurry": {"label": "Seller in a hurry", "d_max": 0.15, "rate": 0.55, "patience": 6, "lowball": 0.78, "max_lowballs": 3, "accept_gap": 0.030,
              "persona": "a seller relocating soon who needs to close quickly, mentions time pressure and other interested buyers"},
}
ROUND = 5000


def inr(x: float) -> str:
    return f"₹{x / 1e7:.2f} crore" if x >= 1e7 else f"₹{x / 1e5:.1f} lakh"


def _r(x: float, up: bool = False) -> float:
    return float((math.ceil if up else math.floor)(x / ROUND) * ROUND)


@dataclass
class Decision:
    action: str            # counter | accept | hold | final_offer | walk_away
    counter: float
    deal_price: float | None
    pressure: bool
    coaching: list[str]


def new_state(asking: float, fair: float, personality: str, budget: float | None, seed: int | None = None) -> dict:
    if personality not in PERSONALITIES:
        raise ValueError(f"personality must be one of {sorted(PERSONALITIES)}")
    if asking <= 0 or fair <= 0:
        raise ValueError("asking and fair price must be positive")
    P = PERSONALITIES[personality]
    rng = random.Random(seed if seed is not None else random.SystemRandom().randint(0, 2**31))
    overprice = max(0.0, asking / fair - 1)
    discount = P["d_max"] + 0.5 * min(overprice, 0.4)
    floor = asking * (1 - discount) * rng.uniform(0.98, 1.02)
    lo = max(0.70 * asking, 0.85 * fair if fair < asking else 0.0)
    floor = _r(min(max(floor, lo), 0.99 * asking), up=True)
    return {
        "personality": personality, "asking_price": float(asking), "fair_price": float(fair), "budget": budget,
        "counter": float(asking), "turn": 0, "lowballs": 0, "last_offer": None, "status": "open", "final_price": None,
        "pressure_used": False,
        "hidden": {"floor": floor},          # never leaves the backend
    }


def _coaching(s: dict, offer: float, prev: float | None) -> list[str]:
    fair, ask, P = s["fair_price"], s["asking_price"], s["personality"]
    walk = min(s["budget"], fair * 1.10) if s.get("budget") else fair * 1.10
    tips = []
    if prev is None:
        if offer > fair:
            tips.append(f"You opened above our fair estimate ({inr(fair)}). Opening lower (around {inr(fair * 0.9)}) leaves room to move up.")
        elif offer < 0.8 * fair:
            tips.append("Very aggressive opening. A lowball can make sellers stop conceding; justify it with comparable listings.")
        else:
            tips.append("Reasonable anchor: below the fair estimate but defensible with data.")
    else:
        step = (offer - prev) / ask
        if offer < prev:
            tips.append("You lowered your offer after a previous one. That damages trust; hold or raise in small steps instead.")
        elif step > 0.03:
            tips.append(f"You raised by {step * 100:.1f}% of the asking price in one step. Smaller increments (1-2%) signal you are near your limit.")
    if offer > walk:
        tips.append(f"This offer is above your walk-away price ({inr(walk)}). Consider walking away instead.")
    tips.append({"stubborn": "Stubborn sellers respond to evidence: cite similar listings and price per sq ft, and move slowly.",
                 "friendly": "Friendly sellers value rapport: ask what flexibility they have on price, fittings or the payment schedule.",
                 "hurry": "This seller wants speed: offer a quick token amount or fast loan approval in exchange for a lower price."}[P])
    return tips


def apply_offer(s: dict, offer: float) -> Decision:
    if s["status"] not in ("open", "final_offer"):
        raise ValueError(f"negotiation is already {s['status']}")
    ask, P = s["asking_price"], PERSONALITIES[s["personality"]]
    if offer <= 0 or offer > ask * 1.2:
        raise ValueError("offer must be positive and not more than 120% of the asking price")
    floor, counter = s["hidden"]["floor"], s["counter"]
    prev = s["last_offer"]
    s["turn"] += 1
    t = s["turn"]
    tips = _coaching(s, offer, prev)
    pressure = s["personality"] == "hurry" and t == 2 and not s["pressure_used"]
    if pressure:
        s["pressure_used"] = True
    s["last_offer"] = float(offer)

    def deal(price):
        s["status"], s["final_price"] = "deal", float(price)
        return Decision("accept", float(price), float(price), pressure, tips)

    if offer >= counter:
        return deal(counter)
    if s["status"] == "final_offer":                      # buyer rejected the final offer with a lower number
        if offer >= floor and counter - offer <= P["accept_gap"] * ask:
            return deal(offer)
        s["status"] = "walked_away"
        return Decision("walk_away", counter, None, pressure, tips)
    if offer >= floor:
        if counter - offer <= P["accept_gap"] * ask or t >= P["patience"] - 1 or (s["personality"] == "hurry" and t >= 4):
            return deal(_r(offer, up=True))
        new = max(offer, counter - P["rate"] * (counter - offer))
    else:
        if offer < P["lowball"] * floor:
            s["lowballs"] += 1
            if s["lowballs"] > P["max_lowballs"]:
                s["status"] = "walked_away"
                return Decision("walk_away", counter, None, pressure, tips)
            rate = 0.0 if s["personality"] == "stubborn" else P["rate"] * 0.3
        else:
            rate = P["rate"] * (0.6 if (prev is not None and offer < prev) else 1.0)
        new = max(floor, counter - rate * (counter - offer))
    new = max(_r(new, up=True), floor)
    new = min(new, counter)
    action = "hold" if new >= counter else "counter"
    s["counter"] = new
    if t >= P["patience"]:
        s["status"] = "final_offer"
        action = "final_offer"
    return Decision(action, new, None, pressure, tips)


def accept_counter(s: dict) -> Decision:
    if s["status"] not in ("open", "final_offer"):
        raise ValueError(f"negotiation is already {s['status']}")
    s["status"], s["final_price"] = "deal", float(s["counter"])
    return Decision("accept", s["counter"], s["counter"], False, ["You accepted the seller's counter-offer."])


def walk_away(s: dict) -> None:
    if s["status"] in ("open", "final_offer"):
        s["status"] = "buyer_walked"


def score(s: dict) -> dict | None:
    """Deterministic performance score once the negotiation is closed."""
    if s["status"] in ("open", "final_offer"):
        return None
    ask, fair, floor, P = s["asking_price"], s["fair_price"], s["hidden"]["floor"], PERSONALITIES[s["personality"]]
    turns = max(s["turn"], 1)
    if s["status"] == "deal":
        final = s["final_price"]
        capture = min(max((ask - final) / max(ask - floor, 1.0), 0.0), 1.0)
        vs_fair = 20.0 if final <= fair else 20.0 * max(0.0, 1 - (final / fair - 1) / 0.2)
        eff = 20.0 * max(0.0, 1 - (turns - 1) / P["patience"])
        total = round(60 * capture + vs_fair + eff)
        summary = f"Deal at {inr(final)}: {inr(ask - final)} ({(ask - final) / ask * 100:.1f}%) below the asking price."
    else:
        good_walk = s["counter"] > fair * 1.10
        total = 60 if good_walk else 30
        summary = ("You walked away while the seller was still well above the fair estimate: a sound decision." if good_walk and s["status"] == "buyer_walked"
                   else "No deal was reached." + (" The seller's last price was close to the fair estimate, so a deal was possible." if not good_walk else ""))
    grade = "A" if total >= 80 else "B" if total >= 65 else "C" if total >= 50 else "D"
    return {"score": int(total), "grade": grade, "summary": summary}


def public_view(s: dict) -> dict:
    """Everything the buyer is allowed to see. The hidden floor is deliberately excluded."""
    final = s.get("final_price")
    ask = s["asking_price"]
    return {
        "personality": s["personality"], "personality_label": PERSONALITIES[s["personality"]]["label"],
        "asking_price": ask, "fair_price_estimate": s["fair_price"], "current_seller_price": s["counter"],
        "turn": s["turn"], "max_turns": PERSONALITIES[s["personality"]]["patience"], "status": s["status"],
        "final_price": final,
        "savings_vs_asking": (ask - final) if final is not None else None,
        "savings_pct": round((ask - final) / ask * 100, 2) if final is not None else None,
        "result": score(s),
    }


def build_replay(state: dict, history: list[dict]) -> dict:
    """Round-by-round replay of a FINISHED negotiation (deterministic; uses only buyer-visible information)."""
    if state["status"] in ("open", "final_offer"):
        raise ValueError("replay is available once the negotiation is finished")
    ask, fair = state["asking_price"], state["fair_price"]
    pct = lambda x: round(x / ask * 100, 2)
    rounds, prev_seller, prev_offer, first_offer = [], ask, None, None
    for h in history:
        offer, after, action = h.get("buyer_offer"), float(h["seller_price"]), h["action"]
        r = {"round": h["turn"], "action": action, "buyer_offer": offer, "buyer_message": h.get("buyer_message", ""),
             "seller_message": h["seller_message"], "seller_price_before": prev_seller, "seller_price_after": after,
             "seller_moved_by": prev_seller - after, "seller_moved_pct_of_asking": pct(prev_seller - after), "coaching": h.get("coaching", [])}
        if action == "open":
            r["what_happened"] = f"The seller opened at the asking price of {inr(ask)}."
        elif offer is not None:
            first_offer = first_offer if first_offer is not None else offer
            raise_ = (offer - prev_offer) if prev_offer is not None else None
            r.update({"buyer_raise": raise_, "buyer_raise_pct_of_asking": pct(raise_) if raise_ is not None else None,
                      "offer_vs_asking_pct": round((offer / ask - 1) * 100, 1), "offer_vs_fair_pct": round((offer / fair - 1) * 100, 1),
                      "gap_after": max(after - offer, 0) if action not in ("accept", "walk_away") else 0})
            you = f"You offered {inr(offer)}" + (f" (+{inr(raise_)})" if raise_ and raise_ > 0 else (f" ({inr(raise_)} lower than before)" if raise_ and raise_ < 0 else ""))
            them = {"accept": f"the seller accepted at {inr(after)}", "counter": f"the seller came down {inr(prev_seller - after)} to {inr(after)}",
                    "hold": f"the seller refused to move from {inr(after)}", "final_offer": f"the seller made a final offer of {inr(after)}",
                    "walk_away": "the seller walked away"}.get(action, action)
            r["what_happened"] = f"{you}; {them}."
            prev_offer = offer
        elif action == "accept":
            r["what_happened"] = f"You accepted the seller's price of {inr(after)}."
        else:
            r["what_happened"] = "You walked away."
        rounds.append(r)
        prev_seller = after
    final = state.get("final_price")
    seller_total = ask - (final if final is not None else state["counter"])
    buyer_total = ((final if final is not None else prev_offer) - first_offer) if first_offer is not None and (final or prev_offer) else 0
    moves = [r for r in rounds if r.get("buyer_offer") is not None]
    best = max(moves, key=lambda r: r["seller_moved_by"], default=None)
    lessons, seen = [], set()
    for r in rounds:
        for t in r["coaching"]:
            if t not in seen:
                seen.add(t)
                lessons.append({"round": r["round"], "tip": t})
    return {
        "rounds": rounds,
        "summary": {
            "status": state["status"], "rounds_played": state["turn"], "asking_price": ask, "fair_price_estimate": fair,
            "opening_offer": first_offer, "final_price": final, "savings_vs_asking": (ask - final) if final is not None else None,
            "seller_total_concession": seller_total, "seller_total_concession_pct": pct(seller_total),
            "buyer_total_concession": buyer_total, "buyer_total_concession_pct": pct(buyer_total),
            "final_vs_fair_pct": round((final / fair - 1) * 100, 1) if final is not None else None,
            "biggest_seller_move_round": best["round"] if best and best["seller_moved_by"] > 0 else None,
            "result": score(state),
        },
        "lessons": lessons,
    }
