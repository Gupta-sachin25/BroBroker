import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { MapContainer, TileLayer, Marker, CircleMarker, Tooltip, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { apiGet, apiPost } from "@/lib/api";
import { cleanBody, errMsg, SAMPLE, store, useSlow, type PredictBody, type PredictResult } from "@/lib/bz";
import type { Distribution } from "@/lib/bz2";
import type { AmenitiesResp, HeatmapResp, LocalityScoreResp, PlaceKind } from "@/lib/bz3";
import { inrShort, num, ppsf, titleCase } from "@/lib/format";
import { Card, ErrorBox, Skel, SlowNotice } from "@/components/Layout";
import { CountUp, RingGauge } from "@/components/MotionPrimitives";

// City centres for the 6 largest cities in the data (fallback when a locality has no coordinates).
const CITY_CENTRES: Record<string, [number, number]> = {
  Mumbai: [19.076, 72.8777], Bangalore: [12.9716, 77.5946], Pune: [18.5204, 73.8567],
  Noida: [28.5355, 77.391], Kolkata: [22.5726, 88.3639], Chennai: [13.0827, 80.2707],
};
const LAYERS: { k: PlaceKind; label: string; color: string }[] = [
  { k: "schools", label: "Schools", color: "#2563EB" }, { k: "hospitals", label: "Hospitals", color: "#DC2626" },
  { k: "parks", label: "Parks", color: "#16A34A" }, { k: "transit", label: "Metro / bus", color: "#7C3AED" },
  { k: "shopping", label: "Shopping", color: "#D97706" },
];
const pinIcon = L.divIcon({
  className: "",
  html: '<div style="position:relative;width:30px;height:30px;display:flex;align-items:center;justify-content:center"><span style="position:absolute;inset:-4px;border-radius:9999px;border:2px solid #F59E0B;animation:bz-pulse-ring 2.1s cubic-bezier(.2,.8,.2,1) infinite"></span><div style="width:24px;height:24px;border-radius:50% 50% 50% 0;background:linear-gradient(135deg,#F59E0B,#F97316);border:3px solid #1E2A4A;transform:rotate(-45deg);box-shadow:0 4px 10px rgba(30,42,74,.35)"></div></div>',
  iconSize: [30, 30],
  iconAnchor: [15, 28],
});

function Recenter({ at }: { at: [number, number] }) {
  const map = useMap();
  useEffect(() => { map.setView(at, 14); }, [at[0], at[1]]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

export default function MapPage() {
  const nav = useNavigate();
  const [prop, setProp] = useState<PredictBody>(() => store.lastProperty() ?? SAMPLE);
  const [cityInput, setCityInput] = useState(prop.city);
  const [localityInput, setLocalityInput] = useState(() => titleCase(prop.locality));
  const [cityErr, setCityErr] = useState("");
  const { city, locality } = prop;
  const qs = `city=${encodeURIComponent(city)}&locality=${encodeURIComponent(locality)}`;
  const cities = useQuery({ queryKey: ["cities"], queryFn: () => apiGet<{ city: string; listings: number }[]>("/cities") });
  const inputCity = cities.data?.find((c) => c.city.toLowerCase() === cityInput.trim().toLowerCase())?.city ?? city;
  const locs = useQuery({
    queryKey: ["map-localities", inputCity],
    queryFn: () => apiGet<{ locality: string; listings: number }[]>(`/localities?city=${encodeURIComponent(inputCity)}&min_listings=1`),
    enabled: !!inputCity,
  });
  const heat = useQuery({ queryKey: ["heatmap", city], queryFn: () => apiGet<HeatmapResp>(`/heatmap?city=${encodeURIComponent(city)}`), retry: false });
  const locRow = heat.data?.localities?.find((l) => l.locality === locality);
  const centre = useMemo<{ at: [number, number]; from: string }>(() => {
    if (locRow?.latitude && locRow?.longitude) return { at: [locRow.latitude, locRow.longitude], from: "Locality centre" };
    if (prop.latitude && prop.longitude) return { at: [prop.latitude, prop.longitude], from: "Your coordinates" };
    return { at: CITY_CENTRES[city] ?? CITY_CENTRES.Bangalore, from: CITY_CENTRES[city] ? "City centre (locality coordinates not available)" : "Default map centre" };
  }, [locRow, prop.latitude, prop.longitude, city]);

  const [pin, setPin] = useState<[number, number] | null>(null);
  const [placesAt, setPlacesAt] = useState<[number, number] | null>(null);
  const [on, setOn] = useState<Record<PlaceKind, boolean>>({ schools: true, hospitals: true, parks: true, transit: true, shopping: true });
  const here = pin ?? centre.at;

  function applyLocation(targetCity: string, targetLocality: string) {
    const nextProp: PredictBody = { ...prop, city: targetCity, locality: targetLocality };
    delete nextProp.latitude;
    delete nextProp.longitude;
    setProp(nextProp);
    setCityInput(targetCity);
    setLocalityInput(titleCase(targetLocality));
    setCityErr("");
    setPin(null);
    setPlacesAt(null);
    store.setLastProperty(nextProp);
  }

  async function applyCity(targetCity: string, preferredLocality?: string) {
    let nextLoc = preferredLocality?.trim().toLowerCase() || prop.locality;
    try {
      const cityLocs = await apiGet<{ locality: string; listings: number }[]>(`/localities?city=${encodeURIComponent(targetCity)}&min_listings=1`);
      if (cityLocs.length > 0) {
        const ql = preferredLocality?.trim().toLowerCase() || "";
        const locMatch = ql
          ? cityLocs.find((l) => l.locality === ql) ?? cityLocs.find((l) => l.locality.startsWith(ql)) ?? cityLocs.find((l) => l.locality.includes(ql))
          : undefined;
        nextLoc = locMatch ? locMatch.locality : (ql || cityLocs[0].locality);
      }
    } catch { /* fall back to existing locality if lookup fails */ }
    applyLocation(targetCity, nextLoc);
  }

  function handleCitySearch(e: React.FormEvent) {
    e.preventDefault();
    const q = cityInput.trim();
    if (!q) { setCityErr("Enter a city name."); return; }
    const ql = q.toLowerCase();
    const list = cities.data ?? [];
    const match = list.find((c) => c.city.toLowerCase() === ql)
      ?? list.find((c) => c.city.toLowerCase().startsWith(ql))
      ?? list.find((c) => c.city.toLowerCase().includes(ql));
    if (!match) { setCityErr(`City "${q}" not found. Choose a city from the list.`); return; }
    const locQuery = match.city !== city && localityInput.trim().toLowerCase() === locality.toLowerCase() ? "" : localityInput;
    void applyCity(match.city, locQuery);
  }

  const pred = useQuery({ queryKey: ["map-predict", city, locality, pin], queryFn: () => apiPost<PredictResult>("/predict", cleanBody({ ...prop, ...(pin ? { latitude: pin[0], longitude: pin[1] } : {}) })), retry: false });
  const dist = useQuery({ queryKey: ["dist2", qs], queryFn: () => apiGet<Distribution>(`/distribution?${qs}`), retry: false });
  const amen = useQuery({ queryKey: ["amenities", placesAt], queryFn: () => apiGet<AmenitiesResp>(`/amenities?latitude=${placesAt![0].toFixed(5)}&longitude=${placesAt![1].toFixed(5)}`), enabled: !!placesAt, retry: false, staleTime: Infinity });
  const scoreAt = placesAt && amen.data?.available ? `&latitude=${placesAt[0].toFixed(5)}&longitude=${placesAt[1].toFixed(5)}` : "";
  const score = useQuery({ queryKey: ["loc-score", qs, scoreAt], queryFn: () => apiGet<LocalityScoreResp>(`/locality-score?${qs}${scoreAt}`), retry: false, enabled: !placesAt || !amen.isLoading });
  const slow = useSlow(pred.isLoading || amen.isLoading || heat.isLoading);
  const a = amen.data;
  const nearest = (k: PlaceKind) => a?.places?.[k]?.[0]?.distance_km ?? a?.nearest_km?.[k] ?? null;
  const useDistances = () => {
    const h = nearest("hospitals"), p = nearest("parks");
    nav("/valuation", { state: { prefill: { ...prop, ...(h != null ? { nearest_hospital_km: h } : {}), ...(p != null ? { nearest_park_km: p } : {}) } } });
  };

  return (
    <div className="bz-wrap space-y-5 py-8">
      <div><p className="bz-eyebrow">Map and location</p><h1 className="bz-h1">{titleCase(locality)}, {city}</h1>
        <p className="bz-muted mt-1">Find the property and inspect nearby services. Drag the pin to the exact building; real places load from OpenStreetMap.</p></div>
      <Card>
        <form onSubmit={handleCitySearch} className="flex flex-wrap items-end gap-3" data-testid="map-city-search-form">
          <div className="min-w-[200px] flex-1 sm:max-w-xs">
            <label className="bz-label" htmlFor="map-city-input">City</label>
            <input id="map-city-input" list="map-city-list" className="bz-input" placeholder="Enter city name (e.g. Bangalore, Mumbai)"
              value={cityInput} onChange={(e) => {
                const val = e.target.value;
                setCityInput(val);
                setCityErr("");
                const exact = cities.data?.find((c) => c.city.toLowerCase() === val.trim().toLowerCase());
                if (exact && exact.city !== city) void applyCity(exact.city);
              }} data-testid="map-city-input" />
            <datalist id="map-city-list">{cities.data?.slice(0, 80).map((c) => <option key={c.city} value={c.city} />)}</datalist>
          </div>
          <div className="min-w-[200px] flex-1 sm:max-w-xs">
            <label className="bz-label" htmlFor="map-locality-input">Locality</label>
            <input id="map-locality-input" list="map-locality-list" className="bz-input" placeholder="Enter locality (e.g. Whitefield)"
              value={localityInput} onChange={(e) => {
                const val = e.target.value;
                setLocalityInput(val);
                setCityErr("");
                const exactLoc = locs.data?.find((l) => l.locality.toLowerCase() === val.trim().toLowerCase());
                if (exactLoc && (inputCity !== city || exactLoc.locality !== locality)) applyLocation(inputCity, exactLoc.locality);
              }} data-testid="map-locality-input" />
            <datalist id="map-locality-list">{locs.data?.map((l) => <option key={l.locality} value={titleCase(l.locality)}>{`${l.listings} listings`}</option>)}</datalist>
          </div>
          <button type="submit" className="bz-btn bz-btn-ghost" data-testid="map-city-search-button">Search</button>
          {cityErr && <p className="w-full text-sm text-[#DC2626]" role="alert" data-testid="map-city-error">{cityErr}</p>}
        </form>
      </Card>
      <div className="flex flex-wrap gap-2" data-testid="map-layer-toggles">
        {LAYERS.map((l) => (
          <button key={l.k} className="bz-tab inline-flex items-center gap-2" aria-pressed={on[l.k]} aria-selected={on[l.k]} onClick={() => setOn((s) => ({ ...s, [l.k]: !s[l.k] }))} data-testid={`map-layer-${l.k}`}>
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: l.color, boxShadow: on[l.k] ? `0 0 8px ${l.color}` : "none" }} />
            <span>{l.label}{a?.counts?.[l.k] !== undefined ? ` (${a.counts[l.k]})` : ""}</span>
          </button>))}
        <button className="bz-btn bz-btn-primary" disabled={amen.isFetching} onClick={() => setPlacesAt([here[0], here[1]])} data-testid="map-load-places-button">{amen.isFetching ? "Loading places…" : "Load nearby places"}</button>
      </div>
      <SlowNotice show={slow} />
      <div className="grid gap-5 lg:grid-cols-[1fr_340px]">
        <div className="min-w-0 space-y-5">
          <div className="overflow-hidden rounded-[20px] border border-[#F0DCC0] bg-[#FFFDF8] shadow-[0_8px_28px_rgba(180,120,40,0.12)]" data-testid="map-container">
            {heat.isLoading ? <Skel h={420} /> : (
              <MapContainer center={centre.at} zoom={14} scrollWheelZoom={false} style={{ height: 420, width: "100%" }}>
                <Recenter at={centre.at} />
                <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' />
                {a?.available && LAYERS.filter((l) => on[l.k]).flatMap((l) => (a.places?.[l.k] || []).map((p, i) => (
                  <CircleMarker key={`${l.k}-${i}`} center={[p.latitude, p.longitude]} radius={6} pathOptions={{ color: "#fff", weight: 1.5, fillColor: l.color, fillOpacity: 0.9 }}>
                    <Tooltip>{p.name} · {p.distance_km.toFixed(2)} km (approx., straight-line)</Tooltip>
                  </CircleMarker>)))}
                <Marker position={here} draggable icon={pinIcon} eventHandlers={{ dragend: (e) => { const ll = (e.target as L.Marker).getLatLng(); const pt: [number, number] = [ll.lat, ll.lng]; setPin(pt); setPlacesAt(pt); } }}>
                  <Tooltip direction="top" offset={[0, -24]}>Property pin (drag me)</Tooltip>
                </Marker>
              </MapContainer>)}
          </div>
          <Card testid="map-estimate-card">
            <p className="bz-label">Model estimate</p>
            {pred.isLoading ? <Skel h={32} className="mt-2" /> : pred.error ? <ErrorBox msg={errMsg(pred.error)} /> : pred.data && (<>
              <p className="bz-num mt-1 text-2xl font-semibold text-[#1E2A4A]" data-testid="map-model-estimate"><CountUp value={pred.data.model_estimate} format={inrShort} /></p>
              <p className="bz-muted bz-num text-sm">Range {inrShort(pred.data.model_range[0])} – {inrShort(pred.data.model_range[1])} · Asking price {inrShort(prop.asking_price)}</p>
              {pin ? <span className="bz-badge bz-info mt-2" data-testid="map-refined-note">Estimate refined with your pin</span> : <p className="bz-muted mt-2 text-xs">Drag the pin to refine the estimate with exact coordinates.</p>}
            </>)}
          </Card>
          <Card testid="map-nearby-card">
            <h2 className="bz-h2">Nearby places</h2><p className="bz-muted text-sm">Name and distance from OpenStreetMap · distances approx., straight-line</p>
            {!placesAt ? <p className="bz-muted mt-3 text-sm">Tap "Load nearby places" or drag the pin to load real places around it.</p>
              : amen.isLoading ? <Skel h={120} className="mt-3" /> : amen.error ? <ErrorBox msg={errMsg(amen.error)} />
              : a && !a.available ? <p className="mt-3 text-sm" data-testid="map-places-unavailable"><b>Not available.</b> {a.reason}</p>
              : a && (<div className="mt-3 grid gap-4 sm:grid-cols-2" data-testid="map-nearby-list">
                {LAYERS.map((l) => (
                  <div key={l.k}><p className="bz-label" style={{ color: l.color }}>{l.label}</p>
                    {(a.places?.[l.k] || []).length === 0 ? <p className="bz-muted text-sm">None found within {a.radius_km ?? 2} km (may be unmapped).</p> : (
                      <ul className="mt-1 space-y-1 text-sm">{a.places![l.k]!.slice(0, 3).map((p, i) => <li key={i} className="flex justify-between gap-2"><span className="truncate">{p.name}</span><span className="bz-num whitespace-nowrap text-[#7A6650]">{p.distance_km.toFixed(2)} km</span></li>)}</ul>)}
                  </div>))}
                <p className="bz-muted text-xs sm:col-span-2">{a.distance_note} {a.coverage_note} Source: {a.source}.</p>
              </div>)}
          </Card>
        </div>
        <div className="min-w-0 space-y-5">
          <Card testid="map-locality-summary">
            <h2 className="bz-h2">Locality summary</h2><p className="bz-muted text-sm">{titleCase(locality)}, {city}</p>
            {dist.isLoading ? <Skel h={60} className="mt-3" /> : dist.error ? <p className="mt-3 text-sm"><b>Not available.</b> {errMsg(dist.error)}</p> : dist.data && (
              <dl className="mt-3 space-y-2 text-sm">
                <div className="flex justify-between gap-2"><dt className="bz-muted">Median asking price</dt><dd className="bz-num font-semibold text-[#1E2A4A]">{ppsf(dist.data.median)}</dd></div>
                <div className="flex justify-between gap-2"><dt className="bz-muted">Listings behind median</dt><dd className="bz-num font-semibold">{num(dist.data.records)}</dd></div>
                <div className="flex justify-between gap-2"><dt className="bz-muted">Coordinates</dt><dd className="text-right font-semibold">{pin ? "Your pin" : centre.from}</dd></div>
              </dl>)}
          </Card>
          <Card testid="map-score-card">
            <h2 className="bz-h2">Convenience score</h2>
            {score.isLoading || (placesAt && amen.isLoading) ? <Skel h={60} className="mt-3" /> : score.error ? <p className="mt-3 text-sm"><b>Not available.</b> {errMsg(score.error)}</p> : score.data && (<>
              {score.data.score === null ? (<><p className="mt-2 text-xl font-semibold text-[#B45309]" data-testid="map-score-value">Needs live places</p>
                <p className="bz-muted text-sm">Missing inputs: {score.data.missing_inputs.join(", ")}</p></>)
                : (
                  <div className="mt-3 flex items-center gap-4">
                    <RingGauge value={score.data.score} max={100} size={74} stroke={6} label={`${score.data.score}`} sub="/ 100" />
                    <p className="bz-num text-3xl font-semibold text-[#1E2A4A]" data-testid="map-score-value">{score.data.score} <span className="bz-muted text-base">/ 100</span></p>
                  </div>
                )}
              <ul className="mt-3 space-y-1.5 text-sm">{Object.entries(score.data.inputs).map(([k, v]) => <li key={k} className="flex justify-between gap-2"><span>{titleCase(k.replace(/_/g, " "))}<span className="bz-muted block text-xs">{v.detail}</span></span><span className="bz-num font-semibold text-[#B45309]">{v.score}</span></li>)}</ul>
              <p className="bz-muted mt-3 text-xs">{score.data.formula}</p>
            </>)}
          </Card>
          <Card testid="map-use-distances-card">
            <h2 className="bz-h2">Use these distances</h2>
            <p className="bz-muted bz-num mt-1 text-sm">Nearest hospital: {a?.available && nearest("hospitals") != null ? `${nearest("hospitals")!.toFixed(2)} km` : "Not loaded"} · Nearest park: {a?.available && nearest("parks") != null ? `${nearest("parks")!.toFixed(2)} km` : "Not loaded"}</p>
            <button className="bz-btn bz-btn-primary mt-3 w-full" disabled={!a?.available} onClick={useDistances} data-testid="map-use-distances-button">Copy into the Valuation form</button>
          </Card>
        </div>
      </div>
    </div>
  );
}
