import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  BookmarkCheck,
  Calculator,
  Handshake,
  Home as HomeIcon,
  KeyRound,
  ListChecks,
  MapPin,
  MessageSquareText,
  Scale,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";
import { apiGet } from "@/lib/api";
import { store, type Meta } from "@/lib/bz";
import { num, pct, ppsf, titleCase } from "@/lib/format";
import { Card, Skel } from "@/components/Layout";
import {
  CtaHouseDoodle,
  EmptyHouseDoodle,
  HeroBuildingScene,
  MarketTrendDoodle,
  RangeBarMiniDoodle,
  ScribbleUnderline,
  TinyHousesDivider,
} from "@/components/doodles";
import { ScrollReveal } from "@/components/MotionPrimitives";

interface Trend { city_median_ppsf: number | null; nearby_localities: { locality: string; median_ppsf: number; listings: number }[] }
interface Hist { latest_quarter: string; latest_index: number; yoy_change_pct: number | null; base: string }

const LOCALITY_PHOTOS = [
  { src: "/images/locality-bengaluru-towers.jpg", alt: "Illustrative image of apartment buildings in Bengaluru" },
  { src: "/images/locality-bengaluru-dusk.jpg", alt: "Illustrative image of Bengaluru cityscape at dusk" },
  { src: "/images/locality-mumbai-residential.jpg", alt: "Illustrative image of residential apartment buildings in India" },
  { src: "/images/locality-mumbai-skyline.jpg", alt: "Illustrative image of Indian city skyline at night" },
];

const FEATURES = [
  {
    to: "/valuation",
    title: "Fair price range",
    desc: "See the model estimate, an 80% prediction range, and where the asking price sits against both.",
    Icon: Sparkles,
    featured: true,
  },
  {
    to: "/valuation",
    title: "Comparable listings",
    desc: "Review similar asking-price listings nearby with area, BHK and unit rate side by side.",
    Icon: ListChecks,
  },
  {
    to: "/valuation",
    title: "Separate assumptions",
    desc: "Base model price stays distinct from your optional floor, open-side and amenity assumptions.",
    Icon: SlidersHorizontal,
  },
  {
    to: "/negotiate",
    title: "Negotiation practice",
    desc: "Practise against AI seller personas with coaching grounded in the model range.",
    Icon: Handshake,
  },
  {
    to: "/assistant",
    title: "AI assistant",
    desc: "Ask plain-language questions grounded in the property estimate, factors and locality data.",
    Icon: MessageSquareText,
  },
  {
    to: "/map",
    title: "Map and nearby places",
    desc: "Inspect the locality pin, nearby services from OpenStreetMap, and convenience score.",
    Icon: MapPin,
  },
  {
    to: "/invest",
    title: "Investment calculator",
    desc: "Check EMI, upfront costs, holding costs, rental yield and editable scenario assumptions.",
    Icon: Calculator,
  },
  {
    to: "/saved",
    title: "Saved properties and PDF report",
    desc: "Keep a shortlist, track your due-diligence checklist, compare picks and export a PDF report.",
    Icon: BookmarkCheck,
  },
] as const;

const STEPS = [
  { Icon: HomeIcon, num: "1", title: "Enter the property details", desc: "Add city, locality, area, bedrooms and asking price on the valuation form." },
  { Icon: Scale, num: "2", title: "See the range and the evidence", desc: "Review the model estimate, comparable listings, data quality and separate assumptions." },
  { Icon: KeyRound, num: "3", title: "Negotiate with confidence", desc: "Use your opening offer, target and walk-away guidance or practise with the AI seller." },
] as const;

export default function Home() {
  const nav = useNavigate();
  const recent = store.recent();

  const meta = useQuery({ queryKey: ["meta"], queryFn: () => apiGet<Meta>("/meta") });
  const trend = useQuery({ queryKey: ["trend", "Bangalore"], queryFn: () => apiGet<Trend>("/price-trend?city=Bangalore") });
  const hist = useQuery({ queryKey: ["hist", "Bangalore"], queryFn: () => apiGet<Hist>("/price-history?city=Bangalore"), retry: false });
  const tm = meta.data?.model.test_metrics?.all;

  return (
    <div className="bz-wrap space-y-12 text-[16px]">
      {/* HERO */}
      <section className="bz-hero relative overflow-visible p-6 sm:p-10 lg:min-h-[560px] lg:p-12">
        <div className="grid gap-10 lg:grid-cols-[1.08fr_1fr] lg:items-center">
          <div className="space-y-6">
            <div className="bz-rise flex flex-wrap gap-2">
              <span className="bz-badge bz-info">AI-powered price range</span>
              <span className="bz-badge bz-green">No commission</span>
            </div>

            <h1
              className="bz-rise font-[family-name:var(--font-heading)] text-[40px] font-extrabold leading-[1.08] tracking-[-0.03em] text-[#2B1D0E] sm:text-[52px] lg:text-[60px]"
              style={{ animationDelay: "60ms" }}
              data-testid="home-hero-title"
            >
              Know what a property is{" "}
              <span className="relative inline-block">
                worth
                <ScribbleUnderline className="absolute -bottom-1.5 left-0 h-3 w-full" />
              </span>
              , and see the evidence behind it.
            </h1>

            <p className="bz-rise max-w-xl text-[18px] leading-relaxed text-[#4A3A28] sm:text-[20px]" style={{ animationDelay: "120ms" }}>
              A model estimate with a fair range, comparable listings and the reasons behind the number. Built on public asking-price listings.
            </p>

            <div className="bz-rise flex flex-wrap items-center gap-3.5" style={{ animationDelay: "180ms" }}>
              <button
                type="button"
                className="bz-btn bz-btn-primary min-h-[50px] px-7 text-[15.5px]"
                onClick={() => nav("/valuation")}
                data-testid="home-estimate-button"
              >
                Estimate price
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                className="bz-btn bz-btn-ghost min-h-[50px] px-6 text-[15.5px]"
                onClick={() => nav("/valuation", { state: { sample: true } })}
                data-testid="home-sample-button"
              >
                Try a sample property
              </button>
            </div>

            <div className="bz-rise flex flex-wrap gap-2 pt-1" style={{ animationDelay: "230ms" }}>
              {["Public asking-price listings", "Separate assumptions", "No listing dates in the data"].map((label) => (
                <span
                  key={label}
                  className="inline-flex items-center rounded-full border border-[#E6CEAB] bg-white/80 px-3.5 py-1.5 text-[13px] font-medium text-[#4A3A28]"
                >
                  {label}
                </span>
              ))}
            </div>
          </div>

          {/* Right: large illustrated building scene with 3 floating white chips */}
          <div className="relative mx-auto w-full max-w-[560px] lg:-mr-4">
            <HeroBuildingScene className="h-auto w-full drop-shadow-[0_18px_36px_rgba(180,120,40,0.16)]" />
            <span className="bz-float bz-ambient absolute left-2 top-8 rounded-full border border-[#F0DCC0] bg-white/95 px-3.5 py-1.5 text-[13px] font-bold text-[#1E2A4A] shadow-md sm:left-0">
              Fair price range
            </span>
            <span
              className="bz-float bz-ambient absolute right-1 top-28 rounded-full border border-[#F0DCC0] bg-white/95 px-3.5 py-1.5 text-[13px] font-bold text-[#B45309] shadow-md sm:-right-2"
              style={{ animationDelay: "1.4s" }}
            >
              Comparable evidence
            </span>
            <span
              className="bz-float bz-ambient absolute bottom-10 left-4 rounded-full border border-[#F0DCC0] bg-white/95 px-3.5 py-1.5 text-[13px] font-bold text-[#1E2A4A] shadow-md sm:left-8"
              style={{ animationDelay: "2.8s" }}
            >
              Negotiation coaching
            </span>
          </div>
        </div>
      </section>

      {/* FEATURES GRID */}
      <section className="space-y-6" aria-label="Features">
        <ScrollReveal className="max-w-2xl">
          <p className="bz-eyebrow">Features</p>
          <h2 className="mt-1 font-[family-name:var(--font-heading)] text-3xl font-extrabold tracking-[-0.02em] text-[#2B1D0E] sm:text-4xl">
            Everything you need to check a property
          </h2>
          <p className="bz-muted mt-2 text-[17px]">From a fair price range to negotiation practice, in one place.</p>
        </ScrollReveal>

        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f, i) => {
            const Icon = f.Icon;
            const isFeatured = "featured" in f && f.featured;
            return (
              <ScrollReveal
                key={f.title}
                delayMs={Math.min(i, 7) * 60}
                className={isFeatured ? "md:col-span-2" : ""}
              >
                <Link
                  to={f.to}
                  className="bz-feat-card bz-card flex h-full flex-col justify-between bg-[#FFFDF8] p-6"
                >
                  <div className={isFeatured ? "grid gap-5 sm:grid-cols-[1.15fr_1fr] sm:items-center" : ""}>
                    <div>
                      <div className="bz-feat-icon mb-4 inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-[#F0D2A2] bg-[#FEF3C7] text-[#B45309]">
                        <Icon className="h-6 w-6" />
                      </div>
                      <h3 className="font-[family-name:var(--font-heading)] text-[19px] font-bold text-[#2B1D0E]">{f.title}</h3>
                      <div className="bz-feat-bar mt-1.5 h-[3px] w-16 rounded-full bg-gradient-to-r from-[#F59E0B] to-[#F97316]" />
                      <p className="bz-muted mt-3 text-[15px] leading-relaxed">{f.desc}</p>
                    </div>
                    {isFeatured && (
                      <div className="rounded-2xl border border-[#F0DCC0] bg-[#FFF8EC] p-4">
                        <RangeBarMiniDoodle className="h-16 w-full" />
                        <p className="mt-1 text-center text-[13px] font-medium text-[#7A6650]">Range bar &amp; asking-price marker</p>
                      </div>
                    )}
                  </div>
                  <span className="mt-5 inline-flex items-center gap-1.5 text-[14px] font-bold text-[#B45309]">
                    Open
                    <ArrowRight className="h-4 w-4" />
                  </span>
                </Link>
              </ScrollReveal>
            );
          })}
        </div>
      </section>

      <TinyHousesDivider />

      {/* HOW IT WORKS */}
      <section className="space-y-6" aria-label="How it works">
        <ScrollReveal>
          <p className="bz-eyebrow">How it works</p>
          <h2 className="mt-1 font-[family-name:var(--font-heading)] text-2xl font-extrabold text-[#2B1D0E] sm:text-3xl">
            Three simple steps
          </h2>
        </ScrollReveal>
        <div className="relative grid gap-5 md:grid-cols-3">
          <div className="pointer-events-none absolute left-[16%] right-[16%] top-12 hidden border-t-2 border-dashed border-[#D99B38]/60 md:block" aria-hidden />
          {STEPS.map((st, i) => {
            const Icon = st.Icon;
            return (
              <ScrollReveal key={st.num} delayMs={i * 90}>
                <Card className="relative h-full bg-[#FFFDF8] p-6">
                  <div className="mb-4 flex items-center gap-3">
                    <span className="bz-num z-10 flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border border-[#F0D2A2] bg-[#FEF3C7] text-[#1E2A4A]">
                      <Icon className="h-6 w-6" />
                    </span>
                    <span className="bz-num rounded-full bg-[#1E2A4A] px-2.5 py-0.5 text-[13px] font-bold text-[#FACC89]">Step {st.num}</span>
                  </div>
                  <h3 className="font-[family-name:var(--font-heading)] text-[19px] font-bold text-[#2B1D0E]">{st.title}</h3>
                  <p className="bz-muted mt-2 text-[15px] leading-relaxed">{st.desc}</p>
                </Card>
              </ScrollReveal>
            );
          })}
        </div>
      </section>

      {/* RECENT / POPULAR / SNAPSHOT */}
      <section className="grid gap-5 md:grid-cols-3">
        <Card testid="home-recent-card" className="flex h-full flex-col">
          <h2 className="font-[family-name:var(--font-heading)] text-[19px] font-bold text-[#2B1D0E]">Recent searches</h2>
          {recent.length === 0 ? (
            <div className="mt-4 flex flex-1 flex-col items-center justify-center rounded-xl border border-[#F0DCC0] bg-[#FFF8EC] p-5 text-center">
              <EmptyHouseDoodle className="h-24 w-32" />
              <p className="bz-muted mt-2 text-[14px]">Your last 5 estimates will appear here.</p>
            </div>
          ) : (
            <ul className="mt-3 space-y-1.5">
              {recent.map((r) => (
                <li key={`${r.city}${r.locality}${r.sqft}${r.bhk}`}>
                  <button
                    className="flex min-h-[48px] w-full items-center justify-between gap-2 rounded-xl border border-transparent px-3 text-left transition-colors hover:border-[#F0D2A2] hover:bg-[#FEF3C7]"
                    onClick={() => nav("/valuation", { state: { prefill: r } })}
                    data-testid="home-recent-item"
                  >
                    <span className="font-semibold text-[#2B1D0E]">{titleCase(r.locality)}, {r.city}</span>
                    <span className="bz-muted bz-num text-[13px] whitespace-nowrap">{r.bhk} BHK · {num(r.sqft)} sq ft</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card testid="home-popular-card" className="flex h-full flex-col">
          <h2 className="font-[family-name:var(--font-heading)] text-[19px] font-bold text-[#2B1D0E]">Popular localities · Bangalore</h2>
          <p className="bz-muted text-[13px]">Median asking price</p>
          {trend.isLoading ? (
            <div className="mt-4 space-y-2"><Skel /><Skel /><Skel /></div>
          ) : trend.isError ? (
            <p className="bz-muted mt-3 text-[14px]">Not available right now.</p>
          ) : (
            <div className="mt-4 grid flex-1 grid-cols-2 gap-3">
              {trend.data?.nearby_localities.slice(0, 4).map((l, idx) => {
                const ph = LOCALITY_PHOTOS[idx % LOCALITY_PHOTOS.length];
                return (
                  <div key={l.locality} className="group relative aspect-[4/3] overflow-hidden rounded-xl border border-[#F0DCC0] bg-[#FCE9CF]">
                    <img src={ph.src} alt={`${ph.alt} — ${titleCase(l.locality)}`} loading="lazy" className="h-full w-full object-cover transition-transform duration-300 ease-out group-hover:scale-105" />
                    <div className="absolute inset-0 bg-gradient-to-t from-[#2B1D0E]/90 via-[#B45309]/35 to-transparent" />
                    <div className="absolute inset-x-2.5 bottom-2">
                      <p className="truncate text-[13px] font-semibold text-white">{titleCase(l.locality)}</p>
                      <p className="bz-num text-[13px] font-bold text-[#FACC89]">{ppsf(l.median_ppsf)}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        <Card testid="home-snapshot-card" className="flex h-full flex-col justify-between">
          <div>
            <h2 className="font-[family-name:var(--font-heading)] text-[19px] font-bold text-[#2B1D0E]">Market snapshot · Bangalore</h2>
            {hist.isLoading ? (
              <div className="mt-4 space-y-2"><Skel h={36} /><Skel /></div>
            ) : hist.isError || !hist.data ? (
              <p className="bz-muted mt-3 text-[14px]">Not available: official city index not loaded.</p>
            ) : (
              <div className="mt-4">
                <p className="bz-num text-4xl font-bold text-[#1E2A4A]">{hist.data.latest_index.toFixed(1)}</p>
                <p className="bz-muted mt-1 text-[14px]">RBI House Price Index, {hist.data.latest_quarter} (base {hist.data.base})</p>
                {hist.data.yoy_change_pct !== null && (
                  <span className={`bz-badge mt-3 ${hist.data.yoy_change_pct >= 0 ? "bz-green" : "bz-red"}`}>
                    {pct(hist.data.yoy_change_pct, 1, true)} year on year
                  </span>
                )}
                <p className="bz-muted mt-3 text-[13px]">Official city-level index of registered sales. Not used in the estimate.</p>
              </div>
            )}
          </div>
          <div className="mt-4 rounded-xl border border-[#F0DCC0] bg-[#FFF8EC] p-3">
            <MarketTrendDoodle className="h-14 w-full" />
          </div>
        </Card>
      </section>

      {/* REAL API STATS STRIP */}
      <ScrollReveal>
        <section className="rounded-2xl bg-[#1E2A4A] px-6 py-5 text-[15px] text-[#E2E8F0] shadow-md" data-testid="home-trust-strip">
          {meta.isLoading ? <Skel h={22} className="w-full opacity-40" /> : meta.isError ? <span>Data summary not available right now.</span> : (
            <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-2">
              <span><b className="bz-num text-[#FACC89]">{num(meta.data?.coverage.listings)}</b> listings in <span className="bz-num">{num(meta.data?.coverage.cities)}</span> cities</span>
              <span>Asking prices, not transactions</span>
              {tm && <span>Typical error <b className="bz-num text-[#FACC89]">{pct(tm.median_ape_pct)}</b> on held-out listings</span>}
              <span>No listing dates in the data</span>
              <Link to="/about" className="font-semibold text-[#FACC89] underline-offset-2 hover:underline" data-testid="home-trust-about-link">How it works</Link>
            </div>
          )}
        </section>
      </ScrollReveal>

      {/* FINAL CTA BANNER */}
      <ScrollReveal>
        <section className="bz-hero flex flex-wrap items-center justify-between gap-5 p-6 sm:p-8">
          <div className="flex items-center gap-4">
            <CtaHouseDoodle className="h-16 w-20 shrink-0" />
            <div>
              <h2 className="font-[family-name:var(--font-heading)] text-2xl font-extrabold text-[#2B1D0E] sm:text-3xl">Ready to check a property?</h2>
              <p className="mt-1 text-[16px] text-[#4A3A28]">Get a fair price range, comparable listings and clear limits.</p>
            </div>
          </div>
          <button
            type="button"
            className="bz-btn bz-btn-primary min-h-[50px] px-7 text-[15.5px]"
            onClick={() => nav("/valuation")}
          >
            Estimate price
            <ArrowRight className="h-4 w-4" />
          </button>
        </section>
      </ScrollReveal>
    </div>
  );
}
