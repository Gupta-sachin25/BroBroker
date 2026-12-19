import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { apiPost } from "@/lib/api";
import { errMsg, SAMPLE, store, useSlow } from "@/lib/bz";
import type { ChatResp } from "@/lib/bz2";
import { inrShort, num, titleCase } from "@/lib/format";
import { Card, ErrorBox, SlowNotice } from "@/components/Layout";
import { MascotBot } from "@/components/doodles";

const SUGGESTED = ["Why is the estimate a range?", "Which factors changed this estimate?", "How many listings back this locality?", "Is the asking price above market?", "What should I negotiate?"];
interface Msg { role: "user" | "assistant"; text: string; dataOnly?: boolean }

export default function Assistant() {
  const last = store.lastProperty();
  const p = last ?? SAMPLE;
  const property = { city: p.city, locality: p.locality, sqft: p.sqft, bhk: p.bhk, asking_price: p.asking_price, ...(p.budget ? { budget: p.budget } : {}) };
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [sid, setSid] = useState<string | undefined>();
  const end = useRef<HTMLDivElement>(null);
  const chat = useMutation({
    mutationFn: (message: string) => apiPost<ChatResp>("/assistant/chat", { message, ...(sid ? { session_id: sid } : {}), property } as never),
    onSuccess: (r) => { setSid(r.session_id); setMsgs((m) => [...m, { role: "assistant", text: r.reply, dataOnly: r.model === "data-only" }]); },
  });
  const slow = useSlow(chat.isPending);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [msgs, chat.isPending]);
  const send = (m: string) => { const t = m.trim(); if (!t || chat.isPending) return; setMsgs((x) => [...x, { role: "user", text: t }]); setText(""); chat.mutate(t); };

  return (
    <div className="bz-wrap space-y-5 py-8">
      <div className="flex items-center gap-3">
        <MascotBot className="bz-float bz-ambient h-12 w-12 shrink-0" />
        <div><p className="bz-eyebrow">AI assistant</p><h1 className="bz-h1">Ask about this property</h1></div>
      </div>
      <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
        <Card testid="assistant-chat-card" className="min-w-0">
          <div className="flex flex-wrap items-center gap-2" data-testid="assistant-property-chip">
            <span className="bz-badge bz-info bz-num" style={{ whiteSpace: "normal", height: "auto", lineHeight: 1.4, paddingTop: 5, paddingBottom: 5 }}>{titleCase(p.locality)}, {p.city} · {p.bhk} BHK · {num(p.sqft)} sq ft · Asking price {inrShort(p.asking_price)}</span>
            <span className="bz-muted text-xs">{last ? "From your last estimate" : "Sample property"} · <Link to="/valuation" className="font-semibold text-[#B45309] underline">change</Link></span>
          </div>
          <div className="mt-4 max-h-[52vh] min-h-[240px] space-y-3 overflow-y-auto rounded-2xl border border-[#F0DCC0] bg-[#FFF8EC] p-3.5" aria-live="polite" data-testid="assistant-messages">
            {msgs.length === 0 && (
              <div className="flex flex-col items-center justify-center py-6 text-center">
                <MascotBot className="h-16 w-16 opacity-95" />
                <p className="bz-muted mt-2 text-sm">Pick a suggested question or type your own.</p>
              </div>
            )}
            {msgs.map((m, i) => (
              <div key={i} className={`bz-rise flex items-start gap-2.5 ${m.role === "user" ? "justify-end" : ""}`}>
                {m.role === "assistant" && <MascotBot className="mt-1 h-7 w-7 shrink-0" />}
                <div className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap shadow-sm ${m.role === "user" ? "rounded-br-sm bg-gradient-to-br from-[#F59E0B] to-[#F97316] font-medium text-[#2B1D0E]" : "rounded-bl-sm border border-[#F0DCC0] bg-white text-[#2B1D0E]"}`} data-testid={`assistant-message-${m.role}-${i}`}>
                  {m.text.split(/\*\*(.+?)\*\*/g).map((part, j) => (j % 2 ? <strong key={j}>{part}</strong> : part))}
                  {m.dataOnly && <p className="mt-2 text-xs text-[#B45309]" data-testid="assistant-data-only-note">AI chat is offline; this answer comes straight from BroBroker data.</p>}
                </div>
              </div>))}
            {chat.isPending && (
              <div className="flex items-center gap-2.5" data-testid="assistant-typing">
                <MascotBot className="h-7 w-7 shrink-0" />
                <div className="flex items-center gap-1.5 rounded-2xl border border-[#F0DCC0] bg-white px-4 py-3">
                  {[0, 1, 2].map((d) => (
                    <span key={d} className="h-2 w-2 rounded-full bg-[#F59E0B]" style={{ animation: `bz-typing-dot 1.1s ease-in-out ${d * 160}ms infinite` }} />
                  ))}
                </div>
              </div>
            )}
            <div ref={end} />
          </div>
          <SlowNotice show={slow} />
          {chat.error && <div className="mt-3"><ErrorBox msg={errMsg(chat.error)} /></div>}
          <div className="mt-3 flex flex-wrap gap-2" data-testid="assistant-suggestions">
            {SUGGESTED.map((s) => <button key={s} className="bz-btn bz-btn-ghost min-h-[38px] px-3.5 text-xs" disabled={chat.isPending} onClick={() => send(s)} data-testid={`assistant-suggestion-${s.toLowerCase().replace(/[^a-z]+/g, "-").replace(/-$/, "")}`}>{s}</button>)}
          </div>
          <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); send(text); }}>
            <input className="bz-input flex-1" value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask a question about this property" maxLength={1000} data-testid="assistant-input" />
            <button className="bz-btn bz-btn-primary" disabled={!text.trim() || chat.isPending} data-testid="assistant-send-button">Send</button>
          </form>
        </Card>
        <Card testid="assistant-grounding-card">
          <h2 className="bz-h2">How answers are grounded</h2>
          <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-[#4A3A28]">
            <li>Each answer starts from BroBroker's model estimate, range and factors for the property shown above.</li>
            <li>Locality figures come from asking-price listings, not registered sales.</li>
            <li>The assistant does not invent amenities, legal status, risks or future appreciation. If data is missing it says so.</li>
            <li>Prices and negotiation numbers come from fixed calculations; the AI only explains them.</li>
          </ul>
          <p className="bz-muted mt-3 text-xs">Estimates only. Not an official valuation or legal advice.</p>
        </Card>
      </div>
    </div>
  );
}
