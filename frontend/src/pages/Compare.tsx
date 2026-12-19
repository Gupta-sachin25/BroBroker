import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiGet, apiPost } from "@/lib/api";
import { authStore, cleanBody, errMsg, store, useAuth, useSlow, type PredictBody, type SavedItem } from "@/lib/bz";
import type { CompareResp } from "@/lib/bz2";
import { inrShort, num, ppsf, titleCase } from "@/lib/format";
import { Card, ErrorBox, Skel, SlowNotice } from "@/components/Layout";
import { CountUp, StateIllustration } from "@/components/MotionPrimitives";

const same = (a: PredictBody, b: PredictBody) => JSON.stringify(cleanBody(a)) === JSON.stringify(cleanBody(b));
const tone = (v: string) => (/below|good|buy/i.test(v) ? "bz-green" : /above|limited|walk/i.test(v) ? "bz-red" : "bz-amber");

export default function Compare() {
  const { token } = useAuth();
  const [list, setList] = useState<PredictBody[]>(() => store.compare());
  const persist = (next: PredictBody[]) => { setList(next); localStorage.setItem("bz_compare", JSON.stringify(next)); };
  const saved = useQuery({ queryKey: ["saved"], queryFn: () => apiGet<SavedItem[]>("/saved"), enabled: !!token });
  const run = useMutation({ mutationFn: (props: PredictBody[]) => apiPost<CompareResp>("/compare", { properties: props.map(cleanBody) } as never) });
  const slow = useSlow(run.isPending);
  const toggle = (p: PredictBody) => {
    if (list.some((x) => same(x, p))) persist(list.filter((x) => !same(x, p)));
    else if (list.length < 3) persist([...list, p]);
  };
  const r = run.data;

  return (
    <div className="bz-wrap space-y-5 py-8">
      <div><p className="bz-eyebrow">Compare</p><h1 className="bz-h1">Compare 2–3 properties</h1>
        <p className="bz-muted mt-1">Add properties from a valuation ("Add to compare") or pick them from your saved list.</p></div>
      <div className="grid gap-5 lg:grid-cols-[1fr_340px]">
        <Card testid="compare-selection-card">
          <h2 className="bz-h2">Selected (<span className="bz-num">{list.length}</span> of 3)</h2>
          {list.length === 0 ? (
            <div className="mt-3 flex flex-col items-center rounded-2xl border border-[#F0DCC0] bg-[#FFF8EC] p-5 text-center">
              <StateIllustration kind="empty" alt="No properties selected for comparison" className="h-24 w-36" />
              <p className="bz-muted mt-2 text-sm">Nothing selected yet. <Link className="font-semibold text-[#B45309] underline" to="/valuation">Run a valuation</Link> and tap "Add to compare".</p>
            </div>
          ) : (
            <ul className="mt-3 space-y-2">{list.map((p, i) => (
              <li key={i} className="bz-rise flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#F0DCC0] bg-[#FFF8EC] p-3 text-sm" style={{ animationDelay: `${Math.min(i, 7) * 45}ms` }} data-testid={`compare-selected-${i}`}>
                <span className="bz-num text-[#2B1D0E]">{titleCase(p.locality)}, {p.city} · {p.bhk} BHK · {num(p.sqft)} sq ft · Asking price {inrShort(p.asking_price)}</span>
                <button className="bz-btn bz-btn-ghost min-h-[36px] px-3 text-xs" onClick={() => persist(list.filter((_, j) => j !== i))} data-testid={`compare-remove-${i}`}>Remove</button>
              </li>))}</ul>)}
          <button className="bz-btn bz-btn-primary mt-4" disabled={list.length < 2 || run.isPending} onClick={() => run.mutate(list)} data-testid="compare-run-button">{run.isPending ? "Comparing…" : "Compare"}</button>
          {list.length < 2 && <p className="bz-muted mt-2 text-xs">Select at least 2 properties.</p>}
        </Card>
        <Card testid="compare-saved-card">
          <h2 className="bz-h2">From Saved</h2>
          {!token ? <><p className="bz-muted mt-2 text-sm">Log in to pick from your saved properties.</p><button className="bz-btn bz-btn-ghost mt-3" onClick={authStore.openModal} data-testid="compare-login-button">Log in</button></>
            : saved.isLoading ? <Skel h={60} className="mt-3" /> : saved.error ? <ErrorBox msg={errMsg(saved.error)} />
            : (saved.data || []).length === 0 ? <p className="bz-muted mt-2 text-sm">No saved properties yet.</p>
            : <ul className="mt-3 space-y-2">{saved.data!.map((s) => { const on = list.some((x) => same(x, s.inputs)); return (
              <li key={s.id}><label className={`flex min-h-[44px] cursor-pointer items-center gap-3 rounded-xl border p-3 text-sm transition-colors ${on ? "border-[#F59E0B] bg-[#FEF3C7]" : "border-[#F0DCC0] bg-[#FFFDF8] hover:bg-[#FFF8EC]"}`}>
                <input type="checkbox" className="h-4 w-4 accent-[#F59E0B]" checked={on} disabled={!on && list.length >= 3} onChange={() => toggle(s.inputs)} data-testid={`compare-saved-checkbox-${s.id}`} />
                <span className="bz-num text-[#2B1D0E]">{s.label || `${titleCase(s.inputs.locality)}, ${s.inputs.city}`} · Asking price {inrShort(s.inputs.asking_price)}</span></label></li>); })}</ul>}
        </Card>
      </div>
      <SlowNotice show={slow} />
      {run.isPending && <div className="grid gap-4 md:grid-cols-3">{list.map((_, i) => <Card key={i}><Skel h={24} /><Skel h={120} className="mt-3" /></Card>)}</div>}
      {run.error && <ErrorBox msg={errMsg(run.error)} />}
      {r && (<>
        {r.ranges_overlap && <div className="bz-warn-box" data-testid="compare-overlap-notice"><b>Ranges overlap.</b> The model estimate ranges overlap, so small differences between these properties are not meaningful.</div>}
        <div className={`grid gap-4 ${r.items.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2"}`} data-testid="compare-results">
          {r.items.map((it, i) => (
            <Card key={i} testid={`compare-result-${i}`} className="bz-rise">
              <h2 className="bz-h2">{titleCase(it.locality)}</h2><p className="bz-muted text-sm">{it.city}</p>
              <p className="bz-num mt-2 text-2xl font-bold text-[#1E2A4A]"><CountUp value={it.model_estimate} format={inrShort} /></p>
              <dl className="mt-3 space-y-2 text-sm">
                {([["Area", `${num(it.sqft)} sq ft`], ["BHK", `${it.bhk}`], ["Asking price", inrShort(it.asking_price)], ["Model estimate", inrShort(it.model_estimate)],
                  ["Model range", `${inrShort(it.model_range[0])} – ${inrShort(it.model_range[1])}`], ["Unit rate (model estimate)", ppsf(it.unit_rate_model)], ["Unit rate (asking price)", ppsf(it.asking_price_per_sqft)],
                  ["Locality listings", num(it.listings_in_locality)]] as [string, string][]).map(([k, v]) => (
                  <div key={k} className="flex justify-between gap-2 border-b border-[#F0DCC0] pb-1.5"><dt className="bz-muted">{k}</dt><dd className="bz-num text-right font-semibold text-[#1E2A4A]">{v}</dd></div>))}
              </dl>
              <div className="mt-3 flex flex-wrap gap-1.5"><span className={`bz-badge ${tone(it.market_position)}`}>{it.market_position}</span><span className={`bz-badge ${tone(it.data_quality)}`}>Data quality: {it.data_quality}</span><span className={`bz-badge ${tone(it.verdict)}`}>{it.verdict}</span></div>
              {it.unusual_asking_price && <p className="mt-2 text-xs text-[#B45309]">Unusual asking price: check the listing.</p>}
            </Card>))}
        </div>
        <Card testid="compare-how-to-read"><h2 className="bz-h2">How to read this</h2><p className="mt-2 text-sm text-[#4A3A28]">{r.how_to_read}</p></Card>
      </>)}
    </div>
  );
}
