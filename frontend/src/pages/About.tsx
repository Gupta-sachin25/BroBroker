import { useQuery } from "@tanstack/react-query";
import { apiGet } from "@/lib/api";
import { type Meta } from "@/lib/bz";
import { num, pct } from "@/lib/format";
import { Card, ErrorBox, Skel } from "@/components/Layout";
import { ScrollReveal } from "@/components/MotionPrimitives";

const LIMITS = [
  "The model uses asking prices from listings, not registered transaction prices.",
  "Listing records have no dates, so locality figures are snapshots, not historical series.",
  "Floor, open sides and nearby facilities are rule-based assumptions, not learned model effects.",
  "Title, RERA, encumbrance and legal status are not verified.",
  "Future appreciation is not predicted. Scenarios use the assumptions you enter.",
];

export default function About() {
  const meta = useQuery({ queryKey: ["meta"], queryFn: () => apiGet<Meta>("/meta") });
  const m = meta.data?.model;
  const t = m?.test_metrics?.all;
  const steps = [
    { h: "Public asking-price listings", p: "Listings are cleaned, de-duplicated and standardised (area, price, locality); wrong map coordinates are repaired or removed." },
    { h: "ML base price model", p: `${m?.algorithm?.includes("lgbm") ? "LightGBM gradient-boosting" : m?.algorithm?.includes("hgb") ? "HistGradientBoosting" : "Gradient-boosting"} model trained on listing data; it predicts price per sq ft, multiplied by the area.` },
    { h: "Locality-aware features", p: "Prices of other listings in the locality and nearby localities, city levels and property characteristics, computed without using the property's own price." },
    { h: "Editable assumptions", p: "Floor, open sides and nearby facilities are separate rule-based adjustments, shown as assumptions." },
    { h: "Fair range and verdict", p: "An 80% range calibrated on held-out listings, a reliability label, the asking-price position and a budget-aware verdict." },
  ];
  return (
    <div className="bz-wrap space-y-6">
      <div><p className="bz-eyebrow">About BroBroker</p><h1 className="bz-h1 mt-1 text-3xl">Data &amp; limits</h1></div>
      <div className="relative overflow-hidden rounded-2xl border border-[#F0DCC0] shadow-md">
        <div className="aspect-[21/7] w-full overflow-hidden">
          <img src="/images/about-india-skyline.jpg" alt="Illustrative image of an illuminated Indian city skyline at night" loading="lazy" className="h-full w-full object-cover" />
        </div>
        <div className="absolute inset-0 bg-gradient-to-r from-[#1E2A4A]/92 via-[#1E2A4A]/60 to-transparent" />
        <div className="absolute inset-y-0 left-0 flex max-w-xl flex-col justify-center p-6">
          <p className="bz-eyebrow text-[#FACC89]">Our promise</p>
          <p className="mt-1 text-lg font-semibold text-white sm:text-xl">Show the evidence behind the estimate. Never present an estimate as a guaranteed sale price.</p>
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-4">
          <Card testid="about-steps-card"><h2 className="bz-h2">How the estimate is built</h2>
            <ol className="relative mt-4 space-y-4 before:absolute before:bottom-4 before:left-[17px] before:top-4 before:w-px before:bg-gradient-to-b before:from-[#F59E0B] before:to-[#FACC89]/40">{steps.map((s, i) => (
              <ScrollReveal key={s.h} delayMs={i * 55}>
                <li className="relative flex gap-3"><span className="bz-num z-10 flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#F0D2A2] bg-[#FEF3C7] font-bold text-[#B45309]">{String(i + 1).padStart(2, "0")}</span>
                  <div><p className="font-semibold text-[#2B1D0E]">{s.h}</p><p className="bz-muted text-sm">{s.p}</p></div></li>
              </ScrollReveal>))}</ol></Card>
          <section className="rounded-2xl bg-[#1E2A4A] p-5 text-white shadow-md" data-testid="about-promise"><p className="bz-eyebrow text-[#FACC89]">Our promise</p>
            <p className="mt-1 text-lg font-semibold">Show the evidence behind the estimate. Never present an estimate as a guaranteed sale price.</p></section>
        </div>
        <Card testid="about-performance-card"><h2 className="bz-h2">Model performance and known limits</h2>
          {meta.isLoading ? <div className="mt-3 grid grid-cols-3 gap-3"><Skel h={70} /><Skel h={70} /><Skel h={70} /></div> : meta.isError ? <div className="mt-3"><ErrorBox msg="Model figures are not available right now." /></div> : !t ? <p className="bz-muted mt-2">Not available.</p> : (
            <>
              <div className="mt-4 grid grid-cols-3 gap-3" data-testid="about-metrics">
                <div className="rounded-xl border border-[#F0DCC0] bg-[#FFF8EC] p-3"><p className="bz-label">Typical error</p><p className="bz-num text-2xl font-bold text-[#1E2A4A]">{pct(t.median_ape_pct)}</p></div>
                <div className="rounded-xl border border-[#F0DCC0] bg-[#FFF8EC] p-3"><p className="bz-label">Within 20%</p><p className="bz-num text-2xl font-bold text-[#16A34A]">{pct(t.within_20pct)}</p></div>
                <div className="rounded-xl border border-[#F0DCC0] bg-[#FFF8EC] p-3"><p className="bz-label">R²</p><p className="bz-num text-2xl font-bold text-[#B45309]">{t.r2_price.toFixed(2)}</p></div>
              </div>
              <p className="bz-muted bz-num mt-2 text-xs">Measured on {num(m?.test_rows)} held-out listings, including localities never seen in training{m?.test_metrics?.unseen_locality ? ` (unseen localities: ${pct(m.test_metrics.unseen_locality.median_ape_pct)} typical error)` : ""}. Model {meta.data?.model_version}.</p>
            </>)}
          <ul className="mt-4 list-disc space-y-2 pl-5 text-sm text-[#4A3A28]" data-testid="about-limits">{LIMITS.map((l) => <li key={l}>{l}</li>)}</ul>
          {meta.data && <p className="bz-muted bz-num mt-4 text-xs">{num(meta.data.coverage.listings)} listings · {num(meta.data.coverage.localities)} localities · {num(meta.data.coverage.cities)} cities. Data sources: public Kaggle listing datasets; the RBI House Price Index is separate official context where shown.</p>}
        </Card>
      </div>
    </div>
  );
}
