import { useEffect, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "@/lib/api";
import { errMsg, store, SAMPLE, useSlow } from "@/lib/bz";
import type { Distribution, HistoryResp, TrendResp, TypesResp } from "@/lib/bz2";
import { num, pct, ppsf, titleCase } from "@/lib/format";
import { Card, ErrorBox, Skel, SlowNotice } from "@/components/Layout";

function ChartCard({ title, unit, scope, source, records, takeaway, testid, children }: { title: string; unit: string; scope: string; source: string; records: string; takeaway?: string; testid: string; children: ReactNode }) {
  return (
    <Card testid={testid}>
      <h2 className="bz-h2">{title}</h2>
      <div className="mt-2 flex flex-wrap gap-1.5 text-xs">
        <span className="bz-badge bz-info">Unit: {unit}</span>
        <span className="bz-badge bz-info">Scope: {scope}</span>
        <span className="bz-badge bz-info bz-num">{records}</span>
      </div>
      <div className="mt-4">{children}</div>
      {takeaway && <p className="bz-num mt-4 text-sm font-medium text-[#2B1D0E]" data-testid={`${testid}-takeaway`}>{takeaway}</p>}
      <p className="bz-muted mt-1 text-xs">Source: {source}</p>
    </Card>
  );
}

// Horizontal bars: label column, gradient bar, value column, with smooth grow-in.
function HBars({ rows, highlight, testid }: { rows: { label: string; value: number; sub?: string }[]; highlight?: string; testid: string }) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  const [go, setGo] = useState(false);
  useEffect(() => { const id = requestAnimationFrame(() => setGo(true)); return () => cancelAnimationFrame(id); }, [rows]);
  return (
    <div className="space-y-2.5" data-testid={testid}>
      {rows.map((r, i) => {
        const isHi = r.label === highlight;
        return (
          <div key={r.label} className="bz-rise grid grid-cols-[minmax(90px,34%)_1fr_auto] items-center gap-2.5 text-sm" style={{ animationDelay: `${Math.min(i, 7) * 45}ms` }}>
            <span className={`truncate ${isHi ? "font-semibold text-[#B45309]" : "text-[#2B1D0E]"}`} title={r.label}>{r.label}{r.sub && <span className="bz-muted bz-num block text-xs">{r.sub}</span>}</span>
            <div className="h-3 overflow-hidden rounded-full bg-[#F5E7D2]">
              <div
                className="h-3 rounded-full"
                style={{
                  width: `${(r.value / max) * 100}%`,
                  background: isHi ? "linear-gradient(90deg, #F59E0B, #F97316)" : "linear-gradient(90deg, #FACC89, #F59E0B)",
                  transformOrigin: "left center",
                  transform: go ? "scaleX(1)" : "scaleX(0)",
                  transition: `transform 520ms cubic-bezier(.2,.8,.2,1) ${Math.min(i, 7) * 40}ms`,
                }}
              />
            </div>
            <span className="bz-num text-xs font-semibold whitespace-nowrap text-[#1E2A4A]">{ppsf(r.value)}</span>
          </div>
        );
      })}
    </div>
  );
}

function IndexLine({ data }: { data: { quarter: string; index: number }[] }) {
  const [hover, setHover] = useState<number | null>(null);
  const [drawn, setDrawn] = useState(false);
  useEffect(() => { const id = requestAnimationFrame(() => setDrawn(true)); return () => cancelAnimationFrame(id); }, [data]);
  const W = 640, H = 220, L = 42, R = 14, T = 14, B = 44;
  const vals = data.map((d) => d.index);
  const lo = Math.floor(Math.min(...vals) - 2), hi = Math.ceil(Math.max(...vals) + 2);
  const x = (i: number) => L + (i * (W - L - R)) / Math.max(data.length - 1, 1);
  const y = (v: number) => T + ((hi - v) * (H - T - B)) / (hi - lo);
  const step = Math.ceil(data.length / 4);
  const showLabel = (i: number) => i % step === 0 || (i === data.length - 1 && i % step >= step / 2);
  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="RBI city house price index by quarter" data-testid="market-hpi-chart">
        <defs>
          <linearGradient id="hpiLineGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#1E2A4A" />
            <stop offset="100%" stopColor="#B45309" />
          </linearGradient>
        </defs>
        {[lo, (lo + hi) / 2, hi].map((v) => (
          <g key={v}>
            <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="#EADBC4" />
            <text x={L - 6} y={y(v) + 4} fontSize="13" textAnchor="end" fill="#7A6650" className="bz-num">{Math.round(v)}</text>
          </g>
        ))}
        <polyline
          fill="none"
          stroke="url(#hpiLineGrad)"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
          pathLength={100}
          strokeDasharray="100"
          strokeDashoffset={drawn ? 0 : 100}
          style={{ transition: "stroke-dashoffset 700ms cubic-bezier(.2,.8,.2,1)" }}
          points={data.map((d, i) => `${x(i)},${y(d.index)}`).join(" ")}
        />
        {data.map((d, i) => (
          <circle
            key={d.quarter}
            cx={x(i)}
            cy={y(d.index)}
            r={hover === i ? 5.5 : 3.5}
            fill={hover === i ? "#F59E0B" : "#1E2A4A"}
            stroke="#FFFDF8"
            strokeWidth="1.5"
            className="cursor-pointer"
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(null)}
          >
            <title>{`${d.quarter}: ${d.index.toFixed(1)}`}</title>
          </circle>
        ))}
        {data.map((d, i) => showLabel(i) && (
          <text key={`l${d.quarter}`} x={x(i)} y={H - 18} fontSize="14" textAnchor={i === 0 ? "start" : i === data.length - 1 ? "end" : "middle"} fill="#7A6650" className="bz-num">
            {d.quarter.replace(":", " ")}
          </text>
        ))}
      </svg>
      {hover !== null && data[hover] && (
        <div className="pointer-events-none absolute right-2 top-1 rounded-xl border border-[#F0DCC0] bg-[#FFFDF8] px-2.5 py-1 text-xs text-[#2B1D0E] shadow-md">
          <span className="bz-num font-semibold">{data[hover].quarter}: {data[hover].index.toFixed(1)}</span>
        </div>
      )}
    </div>
  );
}

function Histogram({ d }: { d: Distribution }) {
  const h = d.histogram || [];
  const max = Math.max(...h.map((b) => b.count), 1);
  const [hover, setHover] = useState<number | null>(null);
  return (
    <div className="relative" data-testid="market-distribution-chart">
      <div className="flex h-40 items-end gap-1">
        {h.map((b, i) => {
          const mid = d.median !== undefined && d.median >= b.from && d.median < b.to;
          return (
            <div
              key={b.from}
              className="flex-1 cursor-pointer rounded-t transition-opacity duration-150 hover:opacity-90"
              title={`${ppsf(b.from)} – ${ppsf(b.to)}: ${b.count} listings`}
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
              style={{
                height: `${(b.count / max) * 100}%`,
                background: mid ? "linear-gradient(180deg, #F97316, #F59E0B)" : "linear-gradient(180deg, #FACC89, #FCE1C3)",
                minHeight: 3,
              }}
            />
          );
        })}
      </div>
      {hover !== null && h[hover] && (
        <div className="pointer-events-none absolute right-2 top-1 rounded-xl border border-[#F0DCC0] bg-[#FFFDF8] px-2.5 py-1 text-xs text-[#2B1D0E] shadow-md">
          <span className="bz-num">{ppsf(h[hover].from)} – {ppsf(h[hover].to)}: <b>{num(h[hover].count)}</b></span>
        </div>
      )}
      {h.length > 0 && <div className="bz-muted bz-num mt-2 flex justify-between text-xs"><span>{ppsf(h[0].from)}</span><span>{ppsf(h[h.length - 1].to)}</span></div>}
    </div>
  );
}

export default function Market() {
  const last = store.lastProperty() ?? SAMPLE;
  const [city, setCity] = useState(last.city);
  const [locality, setLocality] = useState(last.locality);
  const cities = useQuery({ queryKey: ["cities"], queryFn: () => apiGet<{ city: string; listings: number }[]>("/cities") });
  const locs = useQuery({ queryKey: ["localities", city], queryFn: () => apiGet<{ locality: string; listings: number }[]>(`/localities?city=${encodeURIComponent(city)}`), enabled: !!city });
  const c = encodeURIComponent(city), qs = `city=${c}&locality=${encodeURIComponent(locality)}`;
  const hist = useQuery({ queryKey: ["history", city], queryFn: () => apiGet<HistoryResp>(`/price-history?city=${c}`), retry: false });
  const trend = useQuery({ queryKey: ["trend", city], queryFn: () => apiGet<TrendResp>(`/price-trend?city=${c}`), retry: false });
  const dist = useQuery({ queryKey: ["dist2", qs], queryFn: () => apiGet<Distribution>(`/distribution?${qs}`), enabled: !!locality, retry: false });
  const types = useQuery({ queryKey: ["types", qs], queryFn: () => apiGet<TypesResp>(`/property-types?${qs}`), enabled: !!locality, retry: false });
  const slow = useSlow(hist.isLoading || trend.isLoading || dist.isLoading || types.isLoading);
  const loading = <><Skel h={24} /><Skel h={140} className="mt-3" /></>;

  const tr = trend.data;
  const top = tr ? [...tr.nearby_localities].slice(0, 8) : [];
  if (tr && !top.some((l) => l.locality === locality)) { const me = tr.nearby_localities.find((l) => l.locality === locality); if (me) top.push(me); }
  const meRow = tr?.nearby_localities.find((l) => l.locality === locality);
  const d = dist.data, t = types.data, h = hist.data;

  return (
    <div className="bz-wrap space-y-5 py-8">
      <div><p className="bz-eyebrow">Market analytics</p><h1 className="bz-h1">Prices in {titleCase(city)}</h1>
        <a href="/advanced" className="mt-1 inline-block text-sm font-semibold text-[#B45309] underline" data-testid="market-advanced-link">Advanced location intelligence</a></div>
      <Card>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="bz-label">City
            <select className="bz-input mt-1" value={city} onChange={(e) => { setCity(e.target.value); setLocality(""); }} data-testid="market-city-select">
              {(cities.data || [{ city, listings: 0 }]).map((x) => <option key={x.city} value={x.city}>{x.city}{x.listings ? ` (${num(x.listings)} listings)` : ""}</option>)}
            </select></label>
          <label className="bz-label">Locality
            <select className="bz-input mt-1" value={locality} onChange={(e) => setLocality(e.target.value)} data-testid="market-locality-select">
              <option value="">Choose a locality</option>
              {(locs.data || []).map((x) => <option key={x.locality} value={x.locality}>{titleCase(x.locality)} ({num(x.listings)})</option>)}
            </select></label>
        </div>
      </Card>
      <p className="rounded-xl border border-red-200 bg-[#FEE2E2] px-4 py-3 text-sm font-medium text-[#B91C1C]" data-testid="market-no-dates-note">Listing data has no dates. Locality charts are snapshots, not historical trends.</p>
      <SlowNotice show={slow} />
      <div className="grid gap-5 lg:grid-cols-2">
        <ChartCard testid="market-hpi-card" title="Official city price index (RBI)" unit={h?.base ? `index, ${h.base}` : "index"} scope={`City: ${h?.hpi_city ?? titleCase(city)}`} source={h?.source ?? "Reserve Bank of India, House Price Index"} records={h ? `${h.city_index.length} quarters` : "Quarterly series"}
          takeaway={h ? (h.yoy_change_pct != null ? `City index changed ${pct(h.yoy_change_pct, 1, true)} over the latest year. This is a city-wide figure, not this locality.` : "Year-on-year change is not available for this series.") : undefined}>
          {hist.isLoading ? loading : hist.error ? <p className="bz-muted text-sm" data-testid="market-hpi-unavailable"><b>Not available.</b> {errMsg(hist.error)}</p> : h && <><IndexLine data={h.city_index} />{h.note && <p className="bz-muted text-xs">{h.note}</p>}</>}
        </ChartCard>
        <ChartCard testid="market-localities-card" title="Locality comparison" unit="₹ per sq ft (asking, median)" scope={`City: ${titleCase(city)}, top localities by listings`} source="BroBroker listing data (asking prices)" records={tr ? `${num(top.reduce((s, l) => s + l.listings, 0))} listings shown` : "Listings"}
          takeaway={tr ? (meRow ? `${titleCase(locality)} median asking rate is ${ppsf(meRow.median_ppsf)} vs the city median of ${ppsf(tr.city_median_ppsf)}.` : `City median asking rate: ${ppsf(tr.city_median_ppsf)}.`) : undefined}>
          {trend.isLoading ? loading : trend.error ? <ErrorBox msg={errMsg(trend.error)} /> : <HBars testid="market-localities-bars" highlight={titleCase(locality)} rows={top.map((l) => ({ label: titleCase(l.locality), value: l.median_ppsf, sub: `${num(l.listings)} listings` }))} />}
        </ChartCard>
        <ChartCard testid="market-distribution-card" title="Price distribution" unit={d?.unit ?? "₹ per sq ft (asking)"} scope={d ? `${titleCase(d.scope)}: ${titleCase(d.scope === "locality" ? locality : city)}` : "Locality"} source="BroBroker listing data (asking prices)" records={d ? `${num(d.records)} listings` : "Listings"}
          takeaway={d?.median !== undefined ? `Median ${ppsf(d.median)}. The middle half of listings ask between ${ppsf(d.p25)} and ${ppsf(d.p75)}.` : undefined}>
          {!locality ? <p className="bz-muted text-sm">Choose a locality to see its distribution.</p> : dist.isLoading ? loading : dist.error ? <p className="bz-muted text-sm"><b>Not available.</b> {errMsg(dist.error)}</p> : d && <Histogram d={d} />}
        </ChartCard>
        <ChartCard testid="market-bhk-card" title="BHK comparison" unit={t?.unit ?? "₹ per sq ft (asking, median)"} scope={t ? `${titleCase(t.scope)}: ${titleCase(t.scope === "locality" ? locality : city)}` : "Locality"} source="BroBroker listing data (asking prices)" records={t ? `${num(t.groups.reduce((s, g) => s + g.records, 0))} listings` : "Listings"}
          takeaway={t && t.groups.length > 1 ? `${t.groups[0].group} median ${ppsf(t.groups[0].median_ppsf)}; ${t.groups[t.groups.length - 1].group} median ${ppsf(t.groups[t.groups.length - 1].median_ppsf)}.` : undefined}>
          {!locality ? <p className="bz-muted text-sm">Choose a locality to compare BHK sizes.</p> : types.isLoading ? loading : types.error ? <p className="bz-muted text-sm"><b>Not available.</b> {errMsg(types.error)}</p> : t && (<>
            <HBars testid="market-bhk-bars" rows={t.groups.map((g) => ({ label: g.group, value: g.median_ppsf, sub: `${num(g.records)} listings` }))} />
            {t.by_status && t.by_status.length > 0 && <><p className="bz-label mt-4">By construction status</p><HBars testid="market-status-bars" rows={t.by_status.map((g) => ({ label: g.group, value: g.median_ppsf, sub: `${num(g.records)} listings` }))} /></>}
            {t.note && <p className="bz-muted mt-3 text-xs">{t.note}</p>}</>)}
        </ChartCard>
      </div>
    </div>
  );
}
