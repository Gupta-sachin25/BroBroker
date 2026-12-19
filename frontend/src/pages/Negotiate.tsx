import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiPost } from "@/lib/api";
import { SAMPLE, errMsg, propKey, store, useSlow, type NegSession, type ReplayResp } from "@/lib/bz";
import { inrShort, num, titleCase } from "@/lib/format";
import { Card, ErrorBox, Skel, SlowNotice } from "@/components/Layout";
import { SellerAvatar } from "@/components/doodles";
import { CountUp, RingGauge } from "@/components/MotionPrimitives";

const TABS = [
  { id: "stubborn", label: "Stubborn" },
  { id: "friendly", label: "Friendly" },
  { id: "hurry", label: "In a hurry" },
] as const;
const OPEN = ["open", "final_offer"];
const CONFETTI = [-64, -44, -24, -8, 12, 28, 48, 66, -52, 18, -32, 40];

export default function Negotiate() {
  const prop = store.lastProperty() ?? SAMPLE;
  const est = store.lastEstimate();
  const walk = est && est.key === propKey(prop) ? est.walk_away_price : null;
  const [persona, setPersona] = useState<"stubborn" | "friendly" | "hurry">("stubborn");
  const [s, setS] = useState<NegSession | null>(null);
  const [offer, setOffer] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const start = useMutation({
    mutationFn: () => apiPost<NegSession>("/negotiation/sessions", { personality: persona, property: { city: prop.city, locality: prop.locality, sqft: prop.sqft, bhk: prop.bhk, asking_price: prop.asking_price, budget: prop.budget } }),
    onSuccess: (d) => { setS(d); setErr(""); }, onError: (e) => setErr(errMsg(e)),
  });
  const act = useMutation({
    mutationFn: (a: { kind: "offer" | "accept" | "walk-away" }) => a.kind === "offer"
      ? apiPost<NegSession>(`/negotiation/sessions/${s!.session_id}/offer`, { offer: Number(offer), message: msg })
      : apiPost<NegSession>(`/negotiation/sessions/${s!.session_id}/${a.kind}`),
    onSuccess: (d) => { setS(d); setMsg(""); setErr(""); }, onError: (e) => setErr(errMsg(e)),
  });
  const done = !!s && !OPEN.includes(s.status);
  const replay = useQuery({ queryKey: ["replay", s?.session_id, s?.status], queryFn: () => apiGet<ReplayResp>(`/negotiation/sessions/${s!.session_id}/replay`), enabled: done, retry: false });
  const slow = useSlow(start.isPending || act.isPending);
  const lastOffer = s ? [...s.history].reverse().find((h) => h.buyer_offer)?.buyer_offer ?? null : null;
  const latestTips = s ? [...s.history].reverse().find((h) => h.coaching?.length)?.coaching ?? [] : [];
  const activeTab = TABS.find((t) => t.id === persona) ?? TABS[0];

  function send(e: React.FormEvent) {
    e.preventDefault();
    if (!(Number(offer) > 0)) { setErr("Enter your offer in rupees."); return; }
    act.mutate({ kind: "offer" });
  }

  return (
    <div className="bz-wrap space-y-5">
      <div><p className="bz-eyebrow">Negotiate</p><h1 className="bz-h1 mt-1 text-3xl">Practise the negotiation</h1>
        <p className="bz-muted mt-1">Role-play against an AI seller with a hidden minimum price, a selectable personality and coaching.</p></div>
      <div className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <Card testid="negotiate-chat-card">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="bz-label">Seller personality</p>
              <div className="flex flex-wrap gap-2" role="tablist">
                {TABS.map((t) => (
                  <button key={t.id} role="tab" aria-selected={persona === t.id} className="bz-tab inline-flex items-center gap-2" disabled={!!s && !done} onClick={() => { setPersona(t.id); setS(null); }} data-testid={`negotiate-tab-${t.id}`}>
                    <SellerAvatar kind={t.id} className="h-6 w-6" />
                    <span>{t.label}</span>
                  </button>
                ))}
              </div>
            </div>
            <div className="flex items-center gap-2.5 rounded-2xl border border-[#F0DCC0] bg-[#FFF8EC] px-3 py-1.5">
              <SellerAvatar kind={persona} className="bz-float bz-ambient h-10 w-10" />
              <div className="text-xs">
                <p className="font-semibold text-[#2B1D0E]">{activeTab.label}</p>
                <p className="bz-muted">AI seller persona</p>
              </div>
            </div>
          </div>
          <p className="bz-muted bz-num mt-3 text-sm" data-testid="negotiate-property">{titleCase(prop.locality)}, {prop.city} · {prop.bhk} BHK · {num(prop.sqft)} sq ft · Asking price {inrShort(prop.asking_price)}
            {!store.lastProperty() && <> · <span className="bz-badge bz-info">Sample property</span></>}</p>
          {!s ? (
            <button className="bz-btn bz-btn-primary mt-4" onClick={() => start.mutate()} disabled={start.isPending} data-testid="negotiate-start-button">{start.isPending ? "Starting…" : "Start negotiation"}</button>
          ) : (
            <>
              <div className="mt-4 max-h-[460px] space-y-3 overflow-y-auto rounded-2xl border border-[#F0DCC0] bg-[#FFF8EC] p-3.5" data-testid="negotiate-chat-log">
                {s.history.map((h, i) => (
                  <div key={i} className="bz-rise space-y-2">
                    {(h.buyer_offer || h.buyer_message) && h.action !== "open" && (
                      <div className="ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-gradient-to-br from-[#F59E0B] to-[#F97316] px-3.5 py-2.5 text-sm text-[#2B1D0E] shadow-sm">
                        <p className="text-[11px] font-bold uppercase opacity-75">You</p>{h.buyer_offer ? <p className="bz-num font-bold">Offer {inrShort(h.buyer_offer)}</p> : null}{h.buyer_message && <p>{h.buyer_message}</p>}
                      </div>)}
                    <div className="flex max-w-[88%] items-start gap-2.5">
                      <SellerAvatar kind={persona} className="mt-1 h-7 w-7 shrink-0" />
                      <div className="rounded-2xl rounded-bl-sm border border-[#F0DCC0] bg-white px-3.5 py-2.5 text-sm text-[#2B1D0E] shadow-sm" data-testid="negotiate-seller-message">
                        <p className="text-[11px] font-bold uppercase text-[#7A6650]">Seller</p><p>{h.seller_message}</p>
                      </div>
                    </div>
                  </div>))}
                {act.isPending && <Skel h={40} className="max-w-[60%]" />}
              </div>
              {!done && (
                <form onSubmit={send} className="mt-3 grid gap-2 sm:grid-cols-[180px_1fr_auto]" data-testid="negotiate-offer-form">
                  <div><label className="bz-label" htmlFor="n-offer">Your offer (₹)</label><input id="n-offer" inputMode="numeric" className="bz-input bz-num" value={offer} onChange={(e) => setOffer(e.target.value.replace(/[^\d]/g, ""))} data-testid="negotiate-offer-input" />
                    {offer && <p className="bz-muted bz-num mt-1 text-xs">{inrShort(Number(offer))}</p>}</div>
                  <div><label className="bz-label" htmlFor="n-msg">Message (optional)</label><input id="n-msg" className="bz-input" value={msg} onChange={(e) => setMsg(e.target.value)} placeholder="e.g. Similar flats nearby ask less" data-testid="negotiate-message-input" /></div>
                  <button className="bz-btn bz-btn-primary self-start sm:mt-[22px]" disabled={act.isPending} data-testid="negotiate-send-button">Send</button>
                </form>)}
              {!done && <div className="mt-2 flex flex-wrap gap-2">
                <button className="bz-btn bz-btn-ghost bz-num" onClick={() => act.mutate({ kind: "accept" })} disabled={act.isPending} data-testid="negotiate-accept-button">Accept seller's price ({inrShort(s.current_seller_price)})</button>
                <button className="bz-btn bz-btn-danger" onClick={() => act.mutate({ kind: "walk-away" })} disabled={act.isPending} data-testid="negotiate-walk-button">Walk away</button></div>}
              {done && <button className="bz-btn bz-btn-ghost mt-3" onClick={() => setS(null)} data-testid="negotiate-new-button">New negotiation</button>}
            </>)}
          <div className="mt-3"><SlowNotice show={slow} />{err && <ErrorBox msg={err} testid="negotiate-error" />}</div>
        </Card>
        <div className="space-y-4">
          <Card testid="negotiate-status-card">
            <div className="flex items-center justify-between gap-3">
              <h2 className="bz-h2">Live status</h2>
              {s && <RingGauge value={s.turn} max={s.max_turns} size={68} stroke={6} label={`${s.turn}/${s.max_turns}`} sub="Round" />}
            </div>
            <dl className="mt-3 space-y-2 text-sm">
              <div className="flex justify-between"><dt className="bz-muted">Round</dt><dd className="bz-num font-semibold text-[#1E2A4A]" data-testid="negotiate-round">{s ? `${s.turn} of ${s.max_turns}` : "Not started"}</dd></div>
              <div className="flex justify-between"><dt className="bz-muted">Your last offer</dt><dd className="bz-num font-semibold text-[#1E2A4A]">{lastOffer ? inrShort(lastOffer) : "None yet"}</dd></div>
              <div className="flex justify-between"><dt className="bz-muted">Seller's price</dt><dd className="bz-num font-semibold text-[#B45309]" data-testid="negotiate-seller-price"><CountUp value={s ? s.current_seller_price : prop.asking_price} format={inrShort} /></dd></div>
              <div className="flex justify-between"><dt className="bz-muted">Model estimate</dt><dd className="bz-num font-semibold text-[#1E2A4A]">{s ? inrShort(s.fair_price_estimate) : est && est.key === propKey(prop) ? inrShort(est.model_estimate) : "Shown after start"}</dd></div>
              <div className="flex justify-between"><dt className="bz-muted">Your walk-away</dt><dd className="bz-num font-semibold text-[#1E2A4A]">{walk ? inrShort(walk) : <Link to="/valuation" className="text-[#B45309] underline">Run an estimate</Link>}</dd></div>
              {s && <div className="flex justify-between"><dt className="bz-muted">Status</dt><dd><span className={`bz-badge ${s.status === "deal" ? "bz-green" : s.status === "final_offer" ? "bz-amber" : OPEN.includes(s.status) ? "bz-info" : "bz-red"}`}>{s.status.replace(/_/g, " ")}</span></dd></div>}
            </dl>
            {!done && latestTips.length > 0 && <div className="mt-3 rounded-xl border border-[#BFDBFE] bg-[#DBEAFE] p-3 text-sm text-[#1E3A8A]" data-testid="negotiate-coaching"><p className="bz-label text-[#1D4ED8]">Coaching</p><ul className="list-disc space-y-1 pl-4">{latestTips.map((t) => <li key={t}>{t}</li>)}</ul></div>}
            <p className="bz-muted mt-3 text-xs">The seller's minimum stays hidden. Prices and the score come from fixed backend rules; the AI only writes the seller's words.</p>
          </Card>
          {done && s && (
            <Card testid="negotiate-end-card" className="bz-rise relative overflow-hidden">
              {s.status === "deal" && (
                <div className="pointer-events-none absolute inset-x-0 top-0 flex justify-center overflow-hidden" aria-hidden>
                  {CONFETTI.map((dx, i) => (
                    <span
                      key={i}
                      className="h-2 w-1.5 rounded-sm"
                      style={{
                        background: i % 3 === 0 ? "#16A34A" : i % 3 === 1 ? "#F59E0B" : "#1E2A4A",
                        ["--dx" as string]: `${dx}px`,
                        animation: `bz-confetti-fall 1.15s cubic-bezier(.2,.8,.2,1) ${i * 35}ms forwards`,
                      }}
                    />
                  ))}
                </div>
              )}
              <span className="bz-badge bz-green">Result</span>
              <div className="mt-3 flex items-center justify-between gap-3">
                <div>
                  {s.final_price !== null ? (<>
                    <p className="bz-num text-3xl font-bold text-[#16A34A]" data-testid="negotiate-saved"><CountUp value={s.savings_vs_asking ?? 0} format={inrShort} /> saved</p>
                    <p className="bz-muted bz-num text-sm">Final {inrShort(s.final_price)} vs asking {inrShort(s.asking_price)}{s.savings_pct !== null ? ` (${s.savings_pct.toFixed(1)}% off)` : ""}</p>
                  </>) : <p className="mt-1 font-semibold text-[#2B1D0E]">No deal reached.</p>}
                  {s.result && <p className="bz-num mt-2 text-base font-semibold text-[#1E2A4A]" data-testid="negotiate-score">Score {s.result.score} / 100 · Grade {s.result.grade}</p>}
                </div>
                {s.result && <RingGauge value={s.result.score} max={100} size={82} stroke={7} label={`${s.result.score}`} sub={s.result.grade} />}
              </div>
              {s.result && <p className="bz-muted mt-2 text-sm">{s.result.summary}</p>}
              {replay.data && replay.data.lessons.length > 0 && <><p className="bz-label mt-3">Coaching</p><ul className="list-disc space-y-1 pl-4 text-sm text-[#4A3A28]">{replay.data.lessons.map((l) => <li key={l.tip}>{l.tip}</li>)}</ul></>}
            </Card>)}
        </div>
      </div>
      {done && (
        <Card testid="negotiate-replay-card">
          <h2 className="bz-h2">Replay</h2>
          {replay.isLoading ? <div className="mt-3 space-y-2"><Skel /><Skel /></div> : replay.isError ? <p className="bz-muted mt-2 text-sm">Replay not available: {errMsg(replay.error)}</p> : (
            <ol className="mt-3 space-y-3">{replay.data?.rounds.map((r, i) => (
              <li key={i} className="bz-rise rounded-xl border border-[#F0DCC0] bg-[#FFF8EC] p-3 text-sm" style={{ animationDelay: `${Math.min(i, 7) * 45}ms` }} data-testid="negotiate-replay-round"><p className="font-semibold text-[#2B1D0E]">Round {r.round}: {r.what_happened}</p>
                {r.coaching.length > 0 && <ul className="bz-muted mt-1 list-disc pl-4">{r.coaching.map((t) => <li key={t}>{t}</li>)}</ul>}</li>))}</ol>)}
        </Card>)}
    </div>
  );
}
