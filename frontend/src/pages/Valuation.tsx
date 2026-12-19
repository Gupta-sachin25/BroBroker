import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiGet, apiPost } from "@/lib/api";
import { SAMPLE, authStore, cleanBody, downloadReport, errMsg, propKey, store, useAuth, useSlow,
  type ComparablesResp, type DistributionResp, type PredictBody, type PredictResult } from "@/lib/bz";
import { inrShort, num, pct, ppsf, titleCase } from "@/lib/format";
import { Card, ErrorBox, Skel, SlowNotice } from "@/components/Layout";
import { CountUp } from "@/components/MotionPrimitives";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

interface FormState { city: string; locality: string; sqft: string; bhk: string; asking: string; budget: string; status: "resale" | "new" | "uc";
  floor: string; total_floors: string; open_sides: string; hosp: string; park: string; planned: "None" | "Hospital" | "Park" | "Metro"; planned_km: string }

const toForm = (p: Partial<PredictBody>): FormState => ({
  city: p.city ?? "", locality: titleCase(p.locality ?? ""), sqft: p.sqft ? String(p.sqft) : "", bhk: p.bhk ? String(p.bhk) : "2",
  asking: p.asking_price ? String(p.asking_price) : "", budget: p.budget ? String(p.budget) : "",
  status: p.under_construction ? "uc" : p.resale === 0 ? "new" : "resale",
  floor: p.floor !== undefined ? String(p.floor) : "", total_floors: p.total_floors ? String(p.total_floors) : "", open_sides: p.open_sides ? String(p.open_sides) : "",
  hosp: p.nearest_hospital_km !== undefined ? String(p.nearest_hospital_km) : "", park: p.nearest_park_km !== undefined ? String(p.nearest_park_km) : "",
  planned: p.planned_development ?? "None", planned_km: p.planned_distance_km !== undefined ? String(p.planned_distance_km) : "",
});
const n = (s: string) => (s.trim() === "" ? undefined : Number(s));
const toBody = (f: FormState): PredictBody => cleanBody({
  city: f.city.trim(), locality: f.locality.trim().toLowerCase(), sqft: Number(f.sqft), bhk: Number(f.bhk), asking_price: Number(f.asking), budget: n(f.budget),
  resale: f.status === "resale" ? 1 : 0, under_construction: f.status === "uc" ? 1 : 0,
  floor: n(f.floor), total_floors: n(f.total_floors), open_sides: n(f.open_sides), nearest_hospital_km: n(f.hosp), nearest_park_km: n(f.park),
  planned_development: f.planned, planned_distance_km: f.planned !== "None" ? n(f.planned_km) : undefined,
});
const verdictCls = (v?: string) => (v === "Buy" ? "bz-green" : v === "Negotiate" ? "bz-amber" : "bz-red");
const posCls = (v?: string) => (v === "Below market" ? "bz-green" : v === "Fair" ? "bz-info" : "bz-red");
const qualCls = (v?: string) => (v === "Good" ? "bz-green" : v === "Fair" ? "bz-amber" : "bz-red");

function Field({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return <div className="group"><label className="bz-label transition-colors group-focus-within:text-[#B45309]" htmlFor={id}>{label}</label>{children}</div>;
}

export default function Valuation() {
  const loc = useLocation();
  const nav = useNavigate();
  const { user } = useAuth();
  const st = (loc.state || {}) as { sample?: boolean; prefill?: Partial<PredictBody> };
  const [f, setF] = useState<FormState>(() => toForm(st.sample ? SAMPLE : st.prefill ?? store.lastProperty() ?? {}));
  const [body, setBody] = useState<PredictBody | null>(st.sample ? cleanBody(SAMPLE) : null);
  const [formErr, setFormErr] = useState("");
  const set = (k: keyof FormState) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  const setOpt = (k: keyof FormState) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const next = { ...f, [k]: e.target.value };
    if (k === "planned" && e.target.value === "None") next.planned_km = "";
    setF(next);
    if (!body) return;
    const nextBody = toBody(next);
    if (nextBody.floor !== undefined && nextBody.total_floors !== undefined && nextBody.floor > nextBody.total_floors) {
      setFormErr("Floor cannot be higher than total floors.");
      return;
    }
    const invalidNum = [nextBody.floor, nextBody.total_floors, nextBody.open_sides, nextBody.nearest_hospital_km, nextBody.nearest_park_km, nextBody.planned_distance_km]
      .some((v) => v !== undefined && (Number.isNaN(v) || v < 0));
    if (invalidNum) return;
    setFormErr("");
    setBody(nextBody);
  };

  const cities = useQuery({ queryKey: ["cities"], queryFn: () => apiGet<{ city: string; listings: number }[]>("/cities") });
  const locs = useQuery({ queryKey: ["localities", f.city], queryFn: () => apiGet<{ locality: string; listings: number }[]>(`/localities?city=${encodeURIComponent(f.city)}`), enabled: !!f.city && !!cities.data?.some((c) => c.city === f.city) });
  const key = body ? propKey(body) + JSON.stringify(body) : "";
  const pred = useQuery({ queryKey: ["predict", key], queryFn: () => apiPost<PredictResult>("/predict", body), enabled: !!body, retry: false, placeholderData: (prev) => prev });
  const qs = body ? `city=${encodeURIComponent(body.city)}&locality=${encodeURIComponent(body.locality)}` : "";
  const comps = useQuery({ queryKey: ["comps", key], queryFn: () => apiGet<ComparablesResp>(`/comparables?${qs}&sqft=${body?.sqft}&bhk=${body?.bhk}`), enabled: !!body, retry: false });
  const dist = useQuery({ queryKey: ["dist", qs], queryFn: () => apiGet<DistributionResp>(`/distribution?${qs}`), enabled: !!body, retry: false });
  const slow = useSlow(pred.isFetching || comps.isFetching);

  useEffect(() => {
    if (pred.data && body) {
      store.setLastProperty(body);
      store.addRecent({ city: body.city, locality: body.locality, sqft: body.sqft, bhk: body.bhk });
      store.setLastEstimate({ model_estimate: pred.data.model_estimate, walk_away_price: pred.data.negotiation.walk_away_price, key: propKey(body) });
    }
  }, [pred.data, body]);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    setFormErr("");
    const b = toBody(f);
    if (!b.city || !b.locality) return setFormErr("City and locality are required.");
    if (!(b.sqft > 100 && b.sqft < 20000)) return setFormErr("Area must be between 100 and 20,000 sq ft.");
    if (!(b.asking_price > 100000)) return setFormErr("Enter the asking price in rupees (more than ₹1 lakh).");
    if (b.floor !== undefined && b.total_floors !== undefined && b.floor > b.total_floors) return setFormErr("Floor cannot be higher than total floors.");
    setBody(b);
    setTimeout(() => document.getElementById("result")?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
  }

  async function save() {
    if (!user) { authStore.openModal(); toast("Log in to save this estimate"); return; }
    try { await apiPost("/saved", { inputs: body, label: `${titleCase(body!.locality)}, ${body!.city}` }); toast.success("Saved to your shortlist"); }
    catch (e) { toast.error(errMsg(e)); }
  }
  async function pdf() {
    try { await downloadReport(body!); } catch (e) { toast.error(errMsg(e)); }
  }

  const r = pred.data;
  const hasAdj = Boolean(r && r.breakdown.adjustments.length > 0);
  const mainPrice = r ? (hasAdj ? r.adjusted_estimate : r.model_estimate) : 0;
  const mainRange: [number, number] = r ? (hasAdj ? r.fair_range : r.model_range) : [0, 0];
  const mainPpsf = r ? (hasAdj ? r.price_per_sqft : r.model_price_per_sqft) : 0;
  const [rangeLo, rangeHi] = mainRange;
  const bar = useMemo(() => {
    if (!r || !body) return null;
    const span = Math.max(rangeHi, body.asking_price) * 1.04 - Math.min(rangeLo, body.asking_price) * 0.96;
    const min = Math.min(rangeLo, body.asking_price) * 0.96;
    const at = (v: number) => `${((v - min) / span) * 100}%`;
    const diff = (body.asking_price / mainPrice - 1) * 100;
    return { at, lo: rangeLo, hi: rangeHi, diff };
  }, [r, body, mainPrice, rangeLo, rangeHi]);

  return (
    <div className="bz-wrap space-y-6">
      <div><p className="bz-eyebrow">Valuation</p><h1 className="bz-h1 mt-1 text-3xl">Check a property</h1></div>
      <form onSubmit={submit} className="grid gap-4 lg:grid-cols-[1.6fr_1fr]" data-testid="valuation-form">
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="bz-h2">Property details</h2><p className="bz-muted text-sm">Required inputs for the estimate</p></div>
            <button type="button" className="bz-btn bz-btn-ghost text-sm" onClick={() => setF(toForm(SAMPLE))} data-testid="valuation-sample-button">Try a sample property</button></div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <Field id="v-city" label="City"><input id="v-city" list="v-city-list" className="bz-input" value={f.city} onChange={set("city")} data-testid="valuation-city-input" />
              <datalist id="v-city-list">{cities.data?.slice(0, 80).map((c) => <option key={c.city} value={c.city} />)}</datalist></Field>
            <Field id="v-loc" label="Locality"><input id="v-loc" list="v-loc-list" className="bz-input" value={f.locality} onChange={set("locality")} data-testid="valuation-locality-input" />
              <datalist id="v-loc-list">{locs.data?.map((l) => <option key={l.locality} value={titleCase(l.locality)}>{`${l.listings} listings`}</option>)}</datalist></Field>
            <Field id="v-type" label="Property type"><select id="v-type" className="bz-input" data-testid="valuation-type-select"><option>Apartment / flat</option></select></Field>
            <Field id="v-sqft" label="Area (sq ft)"><input id="v-sqft" inputMode="numeric" className="bz-input bz-num" value={f.sqft} onChange={set("sqft")} data-testid="valuation-sqft-input" /></Field>
            <Field id="v-bhk" label="Bedrooms"><select id="v-bhk" className="bz-input" value={f.bhk} onChange={set("bhk")} data-testid="valuation-bhk-select">{[1, 2, 3, 4, 5, 6].map((b) => <option key={b} value={b}>{b} BHK</option>)}</select></Field>
            <Field id="v-status" label="Property status"><select id="v-status" className="bz-input" value={f.status} onChange={set("status")} data-testid="valuation-status-select">
              <option value="resale">Resale</option><option value="new">New (ready)</option><option value="uc">Under construction</option></select></Field>
            <Field id="v-ask" label="Asking price (₹)"><input id="v-ask" inputMode="numeric" className="bz-input bz-num" value={f.asking} onChange={set("asking")} data-testid="valuation-asking-input" />
              {f.asking && <p className="bz-muted bz-num mt-1 text-xs">{inrShort(Number(f.asking))}</p>}</Field>
            <Field id="v-budget" label="Your budget (₹, optional)"><input id="v-budget" inputMode="numeric" className="bz-input bz-num" value={f.budget} onChange={set("budget")} data-testid="valuation-budget-input" />
              {f.budget && <p className="bz-muted bz-num mt-1 text-xs">{inrShort(Number(f.budget))}</p>}</Field>
          </div>
          {formErr && <div className="mt-3"><ErrorBox msg={formErr} testid="valuation-form-error" /></div>}
          <button className="bz-btn bz-btn-primary mt-4 w-full sm:w-auto" disabled={pred.isFetching} data-testid="valuation-submit-button">{pred.isFetching ? "Estimating…" : "Estimate fair price"}</button>
        </Card>
        <Card className="bz-card-dashed">
          <h2 className="bz-h2">Optional property adjustments</h2>
          <p className="bz-muted text-sm">These are assumptions, not learned model effects.</p>
          <span className="bz-badge bz-amber mt-2">Assumptions labelled separately</span>
          <div className="mt-4 grid grid-cols-2 gap-3">
            <Field id="v-floor" label="Floor"><input id="v-floor" inputMode="numeric" className="bz-input bz-num" value={f.floor} onChange={setOpt("floor")} data-testid="valuation-floor-input" /></Field>
            <Field id="v-tf" label="Total floors"><input id="v-tf" inputMode="numeric" className="bz-input bz-num" value={f.total_floors} onChange={setOpt("total_floors")} data-testid="valuation-total-floors-input" /></Field>
            <Field id="v-os" label="Open sides"><select id="v-os" className="bz-input" value={f.open_sides} onChange={setOpt("open_sides")} data-testid="valuation-open-sides-select"><option value="">Not set</option>{[1, 2, 3, 4].map((x) => <option key={x}>{x}</option>)}</select></Field>
            <Field id="v-h" label="Hospital (km)"><input id="v-h" inputMode="decimal" className="bz-input bz-num" value={f.hosp} onChange={setOpt("hosp")} data-testid="valuation-hospital-input" /></Field>
            <Field id="v-p" label="Park (km)"><input id="v-p" inputMode="decimal" className="bz-input bz-num" value={f.park} onChange={setOpt("park")} data-testid="valuation-park-input" /></Field>
            <Field id="v-pd" label="Planned development"><select id="v-pd" className="bz-input" value={f.planned} onChange={setOpt("planned")} data-testid="valuation-planned-select">{["None", "Metro", "Hospital", "Park"].map((x) => <option key={x}>{x}</option>)}</select></Field>
            {f.planned !== "None" && <Field id="v-pk" label="Planned distance (km)"><input id="v-pk" inputMode="decimal" className="bz-input bz-num" value={f.planned_km} onChange={setOpt("planned_km")} data-testid="valuation-planned-distance-input" /></Field>}
          </div>
        </Card>
      </form>

      <div id="result" className="scroll-mt-24 space-y-4">
        <SlowNotice show={slow} />
        {pred.isError && <ErrorBox msg={errMsg(pred.error)} testid="valuation-result-error" />}
        {pred.isFetching && !r && <div className="grid gap-4 lg:grid-cols-2"><Card><Skel h={28} /><Skel h={60} className="mt-3" /><Skel className="mt-3" /></Card><Card><Skel h={28} /><Skel h={90} className="mt-3" /></Card></div>}
        {r && body && bar && (
          <div className="bz-rise space-y-4" data-testid="valuation-result">
            <p className="bz-muted bz-num text-sm">{titleCase(r.locality_context.locality)}, {r.locality_context.city} · {body.bhk} BHK · {num(body.sqft)} sq ft · Asking price {inrShort(body.asking_price)} · {r.valuation_date}</p>
            <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
              <Card testid="valuation-estimate-card">
                <p className="bz-eyebrow">{hasAdj ? "With your assumptions" : "Model estimate"}</p>
                <p className="bz-num mt-1 text-4xl font-bold tracking-tight text-[#1E2A4A] sm:text-5xl" data-testid="valuation-model-estimate">
                  <CountUp value={mainPrice} format={inrShort} />
                </p>
                <div className="mt-4 grid gap-4 sm:grid-cols-3">
                  <div><p className="bz-label">Low–high range</p><p className="bz-num font-semibold text-[#1E2A4A]" data-testid="valuation-model-range">{inrShort(mainRange[0])} – {inrShort(mainRange[1])}</p><p className="bz-muted text-xs">80% prediction interval</p></div>
                  <div><p className="bz-label">Unit rate</p><p className="bz-num font-semibold text-[#1E2A4A]">{ppsf(mainPpsf)}</p><p className="bz-muted text-xs">{hasAdj ? "With your assumptions" : "Model estimate"}</p></div>
                  <div><p className="bz-label">Data quality</p>
                    <div className="flex items-center gap-2"><span className={`bz-badge ${qualCls(r.data_quality)}`} data-testid="valuation-data-quality">{r.data_quality}</span>
                      <Popover><PopoverTrigger className="min-h-[32px] text-sm font-semibold text-[#B45309] underline-offset-2 hover:underline" data-testid="valuation-quality-why">Why?</PopoverTrigger>
                        <PopoverContent className="w-72 border border-[#F0DCC0] bg-[#FFFDF8] text-sm text-[#4A3A28] shadow-lg" data-testid="valuation-quality-popover">
                          <p><b className="bz-num text-[#1E2A4A]">{num(r.comparable_records_in_locality)}</b> listings in this locality.</p>
                          <p className="mt-1">Typical error for this data coverage: <b className="bz-num text-[#1E2A4A]">about {pct(r.reliability.typical_error_pct, 1)}</b> (measured on held-out listings).</p>
                          <p className="bz-muted mt-1">{r.reliability.basis} Reliability: {r.reliability.label}.</p>
                        </PopoverContent></Popover></div></div>
                </div>
                {hasAdj && (
                  <div className="mt-5 rounded-2xl border border-dashed border-[#D99B38] bg-[#FEF3C7]/60 p-3.5" data-testid="valuation-adjusted-block">
                    <p className="bz-label text-[#B45309]">Model estimate</p>
                    <p className="bz-num text-xl font-semibold text-[#1E2A4A]">{inrShort(r.model_estimate)} <span className="bz-badge bz-amber ml-1">{pct(r.adjustment_total_pct, 1, true)}</span></p>
                    <p className="bz-muted text-xs">Model estimate adjusted by your floor, open-side and nearby-facility assumptions.</p>
                  </div>)}
                <div className="mt-5">
                  <div className="flex items-center justify-between"><p className="bz-label">Asking price position</p><span className={`bz-badge ${posCls(r.market_position)}`}>{r.market_position}</span></div>
                  <div className="relative mt-6 h-3 rounded-full bg-[#F5E7D2]" data-testid="valuation-range-bar">
                    <div
                      className="absolute h-3 rounded-full bg-gradient-to-r from-[#FACC89] to-[#F59E0B]"
                      style={{
                        left: bar.at(bar.lo),
                        width: `calc(${bar.at(bar.hi)} - ${bar.at(bar.lo)})`,
                        transformOrigin: "left center",
                        transition: "transform 520ms cubic-bezier(.2,.8,.2,1)",
                      }}
                    />
                    <div className="absolute -top-1 h-5 w-1.5 rounded bg-[#1E2A4A]" style={{ left: bar.at(mainPrice), transition: "left 450ms cubic-bezier(.2,.8,.2,1)" }} title="Model estimate" />
                    <div className="absolute -top-6 -translate-x-1/2 text-xs font-bold text-[#DC2626]" style={{ left: bar.at(body.asking_price), transition: "left 450ms cubic-bezier(.2,.8,.2,1)" }}>Asking</div>
                    <div className="absolute -top-1 h-5 w-1.5 -translate-x-1/2 rounded bg-[#DC2626]" style={{ left: bar.at(body.asking_price), transition: "left 450ms cubic-bezier(.2,.8,.2,1)" }} />
                  </div>
                  <div className="bz-muted bz-num mt-2 flex justify-between text-xs"><span>{inrShort(bar.lo)}</span><span>{inrShort(mainPrice)}</span><span>{inrShort(bar.hi)}</span></div>
                  <p className="bz-num mt-2 text-sm font-medium text-[#2B1D0E]" data-testid="valuation-asking-caption">Asking price is {Math.abs(bar.diff).toFixed(0)}% {bar.diff >= 0 ? "above" : "below"} the model estimate.</p>
                </div>
              </Card>
              <Card testid="valuation-verdict-card">
                <p className="bz-eyebrow">Verdict (based on the model estimate)</p>
                <span className={`bz-badge bz-pop mt-2 px-4 py-1.5 text-base ${verdictCls(r.verdict)}`} data-testid="valuation-verdict">{r.verdict}</span>
                {r.verdict_if_assumptions_hold && r.verdict_if_assumptions_hold !== r.verdict && <p className="mt-2 text-sm text-[#2B1D0E]">If your assumptions hold: <b>{r.verdict_if_assumptions_hold}</b></p>}
                <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-[#4A3A28]">{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
                <div className="mt-4 grid grid-cols-3 gap-2 rounded-2xl border border-[#F0DCC0] bg-[#FFF8EC] p-3 text-center" data-testid="valuation-negotiation-numbers">
                  <div><p className="bz-label">Opening offer</p><p className="bz-num font-semibold text-[#1E2A4A]">{inrShort(r.negotiation.opening_offer)}</p></div>
                  <div><p className="bz-label">Target</p><p className="bz-num font-semibold text-[#B45309]">{inrShort(r.negotiation.target_price)}</p></div>
                  <div><p className="bz-label">Walk away</p><p className="bz-num font-semibold text-[#DC2626]">{inrShort(r.negotiation.walk_away_price)}</p></div>
                </div>
                <div className="mt-4 grid grid-cols-2 gap-2">
                  <button className="bz-btn bz-btn-primary" onClick={save} data-testid="valuation-save-button">Save</button>
                  <button className="bz-btn bz-btn-ghost" onClick={pdf} data-testid="valuation-pdf-button">Download PDF</button>
                  <button className="bz-btn bz-btn-ghost" onClick={() => { store.setLastProperty(body); nav("/negotiate"); }} data-testid="valuation-negotiate-button">Practise negotiation</button>
                  <button className="bz-btn bz-btn-ghost" onClick={() => toast.success(`Added to compare (${store.addCompare(body)} of 3)`)} data-testid="valuation-compare-button">Add to compare</button>
                  <button className="bz-btn bz-btn-ghost" onClick={() => { store.setLastProperty(body); nav("/invest"); }} data-testid="valuation-invest-button">Investment calculator</button>
                  <button className="bz-btn bz-btn-ghost" onClick={() => { store.setLastProperty(body); nav("/assistant"); }} data-testid="valuation-assistant-button">Ask the AI assistant</button>
                </div>
              </Card>
            </div>
            {(r.warnings.length > 0 || r.unusual_asking_price) && (
              <div className="bz-warn-box space-y-1" data-testid="valuation-warnings">
                {r.unusual_asking_price && <p><b>Unusual asking price:</b> {typeof r.unusual_asking_price === "string" ? r.unusual_asking_price : "the asking price is far from every comparable listing; check it for a typing error."}</p>}
                {r.warnings.map((w) => <p key={w}>{w}</p>)}
              </div>)}
            <div className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
              <Card testid="valuation-comparables-card">
                <h2 className="bz-h2">Comparable properties</h2><p className="bz-muted text-sm">Similar asking-price listings, not registered transactions{comps.data ? ` · ${num(comps.data.count_candidates)} candidates` : ""}</p>
                {comps.isLoading ? <div className="mt-3 space-y-2"><Skel /><Skel /><Skel /></div> : comps.isError ? <p className="bz-muted mt-2 text-sm">Not available: {errMsg(comps.error)}</p> :
                  comps.data?.comparables.length === 0 ? <p className="bz-muted mt-2 text-sm">Not available: no similar listings within 15 km.</p> : (
                  <div className="mt-3 overflow-x-auto"><table className="bz-table" data-testid="valuation-comparables-table">
                    <thead><tr><th>Locality</th><th>Area</th><th>BHK</th><th>Price</th><th>₹ / sq ft</th><th>Why similar</th></tr></thead>
                    <tbody>{comps.data?.comparables.map((c, i) => (
                      <tr key={i} className="bz-rise" style={{ animationDelay: `${Math.min(i, 7) * 45}ms` }}>
                        <td className="font-medium">{titleCase(c.locality)}</td><td className="bz-num">{num(c.sqft)}</td><td className="bz-num">{c.bhk}</td>
                        <td className="bz-num">{inrShort(c.price)} <span className="bz-badge bz-info ml-1">Asking price</span></td><td className="bz-num">{num(c.price_per_sqft)}</td><td className="bz-muted text-xs">{c.why_similar}</td></tr>))}</tbody>
                  </table></div>)}
              </Card>
              <Card testid="valuation-why-card">
                <h2 className="bz-h2">Why this estimate</h2>
                <ul className="mt-3 space-y-2 text-sm">
                  <li className="flex justify-between"><span>Base model price</span><b className="bz-num">{inrShort(r.breakdown.base_model_price)}</b></li>
                  {r.breakdown.adjustments.map((a, i) => <li key={a.factor} className="bz-rise flex justify-between gap-2" style={{ animationDelay: `${Math.min(i, 7) * 45}ms` }}><span>{a.factor} <span className="bz-badge bz-amber ml-1">assumption</span></span><span className="bz-num">{pct(a.pct, 1, true)}</span></li>)}
                  <li className="flex justify-between border-t border-[#EADBC4] pt-2"><span>{hasAdj ? "With your assumptions" : "Model estimate"}</span><b className="bz-num text-[#1E2A4A]">{inrShort(r.breakdown.final_fair_price)}</b></li>
                </ul>
                {r.main_factors.length > 0 && (<><p className="bz-label mt-4">Main factors in the model estimate</p>
                  <ul className="space-y-1.5 text-sm" data-testid="valuation-main-factors">{r.main_factors.map((m, i) => <li key={m.factor} className="bz-rise flex justify-between gap-2" style={{ animationDelay: `${Math.min(i, 7) * 45}ms` }}><span>{m.factor}</span><span className={`bz-num font-semibold ${m.effect_pct >= 0 ? "text-[#16A34A]" : "text-[#DC2626]"}`}>{pct(m.effect_pct, 1, true)}</span></li>)}</ul></>)}
                {dist.data && dist.data.records > 0 && dist.data.histogram && (
                  <div className="mt-4" data-testid="valuation-distribution"><p className="bz-label">Asking ₹/sq ft in {dist.data.scope.startsWith("locality") ? "this locality" : "this city"} ({num(dist.data.records)} listings)</p>
                    <div className="flex h-16 items-end gap-1">{dist.data.histogram.map((h, i) => { const mx = Math.max(...dist.data!.histogram!.map((x) => x.count)); return <div key={i} title={`${ppsf(h.from)}–${ppsf(h.to)}: ${h.count}`} className="flex-1 rounded-t bg-gradient-to-t from-[#F59E0B] to-[#FACC89]" style={{ height: `${(h.count / mx) * 100}%`, transformOrigin: "bottom", transition: "transform 480ms cubic-bezier(.2,.8,.2,1)" }} />; })}</div>
                    <p className="bz-muted bz-num mt-1 text-xs">Median {ppsf(dist.data.median)} · middle half {num(dist.data.p25)}–{num(dist.data.p75)}</p></div>)}
              </Card>
            </div>
            <Card testid="valuation-limitations-card"><h2 className="bz-h2">Limits of this estimate</h2>
              <ul className="bz-muted mt-2 list-disc space-y-1 pl-5 text-sm">{r.limitations.map((x) => <li key={x}>{x}</li>)}</ul>
              <p className="bz-muted bz-num mt-2 text-xs">Model {r.model_version}. Not an official valuation or a guaranteed sale price.</p></Card>
          </div>)}
      </div>
    </div>
  );
}
