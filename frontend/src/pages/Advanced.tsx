import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import { apiGet } from "@/lib/api";
import { errMsg, SAMPLE, store, useSlow } from "@/lib/bz";
import type { HeatmapResp, LocalityScoreResp } from "@/lib/bz3";
import { num, ppsf, titleCase } from "@/lib/format";
import { Card, Skel, SlowNotice } from "@/components/Layout";
import { RingGauge } from "@/components/MotionPrimitives";

const BAND = ["", "#FFF8EC", "#FCE9CF", "#FACC89", "#F59E0B", "#EA580C"];
const BAND_TEXT = ["", "#4A3A28", "#4A3A28", "#2B1D0E", "#2B1D0E", "#FFFFFF"];
const DISABLED: { title: string; sub: string; lines: string[] }[] = [
  { title: "Infrastructure tracker", sub: "Metro · road · commercial projects", lines: ["Project status: announced / under construction / operational", "Source and last-verified date required"] },
  { title: "Development / satellite view", sub: "Compare dated imagery where licensed", lines: ["Imagery date and provider shown on every layer", "Imagery is not legal verification"] },
  { title: "Risk information", sub: "Flood · traffic · pollution · water · land use", lines: ["Show only reliable datasets with source labels", "Missing or stale layers remain unavailable"] },
  { title: "Scenario analysis", sub: "Conservative · base · optimistic", lines: ["Users control assumptions and time horizon", "Scenarios are not price forecasts"] },
];

export default function Advanced() {
  const prop = store.lastProperty() ?? SAMPLE;
  const [city, setCity] = useState(prop.city);
  const [locality, setLocality] = useState(prop.locality);
  const cities = useQuery({ queryKey: ["cities"], queryFn: () => apiGet<{ city: string; listings: number }[]>("/cities") });
  const heat = useQuery({ queryKey: ["heatmap", city], queryFn: () => apiGet<HeatmapResp>(`/heatmap?city=${encodeURIComponent(city)}`), retry: false });
  const score = useQuery({ queryKey: ["loc-score", `city=${encodeURIComponent(city)}&locality=${encodeURIComponent(locality)}`, ""], queryFn: () => apiGet<LocalityScoreResp>(`/locality-score?city=${encodeURIComponent(city)}&locality=${encodeURIComponent(locality)}`), enabled: !!locality, retry: false });
  const slow = useSlow(heat.isLoading || score.isLoading);
  const h = heat.data, s = score.data;

  return (
    <div className="bz-wrap space-y-5 py-8">
      <div><p className="bz-eyebrow">Market · Advanced</p><h1 className="bz-h1">Advanced location intelligence</h1>
        <p className="bz-muted mt-1">Additional context panels. Values are shown only when reliable source data is available. <Link to="/market" className="font-semibold text-[#B45309] underline">Back to market analytics</Link></p></div>
      <p className="rounded-xl border border-red-200 bg-[#FEE2E2] px-4 py-3 text-sm font-medium text-[#B91C1C]" data-testid="advanced-never-invent-note">The interface never invents amenities, infrastructure status, legal status, risk scores or future appreciation.</p>
      <Card>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="bz-label">City
            <select className="bz-input mt-1" value={city} onChange={(e) => { setCity(e.target.value); setLocality(""); }} data-testid="advanced-city-select">
              {(cities.data || [{ city, listings: 0 }]).map((x) => <option key={x.city} value={x.city}>{x.city}</option>)}
            </select></label>
          <label className="bz-label">Locality (for the score)
            <select className="bz-input mt-1" value={locality} onChange={(e) => setLocality(e.target.value)} data-testid="advanced-locality-select">
              <option value="">Choose a locality</option>
              {(h?.localities || []).map((l) => <option key={l.locality} value={l.locality}>{titleCase(l.locality)}</option>)}
            </select></label>
        </div>
      </Card>
      <SlowNotice show={slow} />
      <div className="grid gap-5 lg:grid-cols-3">
        <Card testid="advanced-heatmap-card" className="min-w-0 lg:col-span-2">
          <h2 className="bz-h2">Price heatmap</h2><p className="bz-muted text-sm">Locality-level price bands · {h?.unit ?? "median asking price, ₹ per sq ft"}</p>
          {heat.isLoading ? <Skel h={200} className="mt-3" /> : heat.error ? <p className="mt-3 text-sm"><b>Not available.</b> {errMsg(heat.error)}</p>
            : h && !h.available ? <p className="mt-3 text-sm"><b>Not available.</b> {h.reason}</p> : h && (<>
            <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs text-[#7A6650]" data-testid="advanced-heatmap-legend">Legend: lower {[1, 2, 3, 4, 5].map((b) => <span key={b} className="inline-block h-3 w-6 rounded border border-[#E6CEAB]" style={{ background: BAND[b] }} />)} higher asking-price bands</div>
            <div className="mt-3 max-h-[420px] overflow-auto">
              <table className="bz-table w-full text-sm" data-testid="advanced-heatmap-table">
                <thead><tr><th className="text-left">Locality</th><th>Band</th><th className="text-right">Median asking price</th><th className="text-right">Listings</th></tr></thead>
                <tbody>{h.localities.map((l, i) => (
                  <tr key={l.locality} className={`bz-rise ${l.locality === locality ? "bg-[#FEF3C7] font-semibold" : ""}`} style={{ animationDelay: `${Math.min(i, 7) * 40}ms` }}>
                    <td>{titleCase(l.locality)}</td>
                    <td className="text-center"><span className="bz-num inline-block min-w-[32px] rounded-md px-2 py-0.5 text-xs font-semibold" style={{ background: BAND[l.band], color: BAND_TEXT[l.band] }}>{l.band}</span></td>
                    <td className="bz-num text-right whitespace-nowrap">{ppsf(l.median_ppsf)}</td><td className="bz-num text-right">{num(l.listings)}</td></tr>))}</tbody>
              </table>
            </div>
            <p className="bz-muted bz-num mt-2 text-xs">{h.bands}. Localities with at least {h.min_listings} listings. {h.note}</p>
          </>)}
        </Card>
        <Card testid="advanced-score-card" className="min-w-0">
          <h2 className="bz-h2">Locality score</h2><p className="bz-muted text-sm">Disclosed score inputs</p>
          {!locality ? <p className="bz-muted mt-3 text-sm">Choose a locality.</p> : score.isLoading ? <Skel h={80} className="mt-3" /> : score.error ? <p className="mt-3 text-sm"><b>Not available.</b> {errMsg(score.error)}</p> : s && (<>
            <div className="mt-3 flex items-center gap-4">
              {s.score !== null && <RingGauge value={s.score} max={100} size={76} stroke={6} label={`${s.score}`} sub="/ 100" />}
              <p className="bz-num text-3xl font-semibold text-[#1E2A4A]" data-testid="advanced-score-value">{s.score ?? "—"} <span className="bz-muted text-base">/ 100</span></p>
            </div>
            {s.score === null && <p className="mt-1 text-sm text-[#B45309]">No score: missing {s.missing_inputs.join(", ")}.</p>}
            <ul className="mt-3 space-y-1.5 text-sm">{Object.entries(s.inputs).map(([k, v]) => <li key={k} className="flex justify-between gap-2"><span>{titleCase(k.replace(/_/g, " "))}<span className="bz-muted block text-xs">{v.detail}</span></span><span className="bz-num font-semibold text-[#B45309]">{v.score}</span></li>)}</ul>
            <p className="bz-muted mt-3 text-xs">{s.formula} {s.note}</p>
          </>)}
        </Card>
        {DISABLED.map((d) => (
          <div key={d.title} className="bz-card relative min-w-0 overflow-hidden bg-[#FFFBF2]" aria-disabled="true" data-testid={`advanced-disabled-${d.title.toLowerCase().replace(/[^a-z]+/g, "-")}`}>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg border border-[#F0D2A2] bg-[#FEF3C7] text-[#B45309]">
                  <Lock className="h-3.5 w-3.5" />
                </span>
                <h2 className="bz-h2">{d.title}</h2>
              </div>
              <span className="bz-badge bz-amber whitespace-nowrap">Source required</span>
            </div>
            <div className="mt-2 select-none opacity-65 blur-[1px]">
              <p className="bz-muted text-sm">{d.sub}</p>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-[#7A6650]">{d.lines.map((x) => <li key={x}>{x}</li>)}</ul>
            </div>
          </div>))}
      </div>
    </div>
  );
}
