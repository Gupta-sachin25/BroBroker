import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { apiPost } from "@/lib/api";
import { errMsg, SAMPLE, store, useSlow } from "@/lib/bz";
import type { InvestBody, InvestResp } from "@/lib/bz2";
import { inrFull, inrShort, pct } from "@/lib/format";
import { Card, ErrorBox, Skel, SlowNotice } from "@/components/Layout";
import { CountUp } from "@/components/MotionPrimitives";

type Field = { k: keyof InvestBody; label: string; step: number; suffix?: string };
const FIELDS: Field[] = [
  { k: "price", label: "Property price (₹)", step: 100000 },
  { k: "down_payment_pct", label: "Down payment", step: 1, suffix: "%" },
  { k: "loan_rate_pct", label: "Interest rate", step: 0.1, suffix: "% / yr" },
  { k: "tenure_years", label: "Loan tenure", step: 1, suffix: "years" },
  { k: "stamp_duty_pct", label: "Stamp duty", step: 0.5, suffix: "%" },
  { k: "registration_pct", label: "Registration", step: 0.5, suffix: "%" },
  { k: "monthly_rent", label: "Expected monthly rent (₹)", step: 1000 },
  { k: "annual_maintenance_pct", label: "Maintenance", step: 0.1, suffix: "% of price / yr" },
  { k: "horizon_years", label: "Holding period", step: 1, suffix: "years" },
  { k: "target_gross_yield_pct", label: "Target gross yield", step: 0.5, suffix: "%" },
];

export default function Invest() {
  const p = store.lastProperty() ?? SAMPLE;
  const [f, setF] = useState<Record<string, string>>({
    price: String(p.asking_price), down_payment_pct: "20", loan_rate_pct: "8.5", tenure_years: "20", stamp_duty_pct: "5", registration_pct: "1",
    monthly_rent: "", annual_maintenance_pct: "1", horizon_years: "5", target_gross_yield_pct: "3",
    appreciation_conservative_pct: "2", appreciation_base_pct: "5", appreciation_optimistic_pct: "8",
  });
  const [body, setBody] = useState<InvestBody | null>(null);
  useEffect(() => {
    const t = setTimeout(() => {
      const out: Record<string, number> = {};
      for (const [k, v] of Object.entries(f)) { if (v.trim() !== "" && isFinite(Number(v))) out[k] = Number(v); }
      setBody(out.price > 0 ? (out as unknown as InvestBody) : null);
    }, 400);
    return () => clearTimeout(t);
  }, [f]);
  const q = useQuery({ queryKey: ["invest", body], queryFn: () => apiPost<InvestResp>("/invest", body as never), enabled: !!body, retry: false, placeholderData: keepPreviousData });
  const slow = useSlow(q.isLoading);
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setF((s) => ({ ...s, [k]: e.target.value }));
  const r = q.data;
  const rent = Number(f.monthly_rent) > 0;

  return (
    <div className="bz-wrap space-y-5 py-8">
      <div className="flex flex-wrap gap-2" role="tablist">
        <Link to="/valuation" className="bz-tab inline-flex items-center" data-testid="invest-tab-valuation">Valuation</Link>
        <span className="bz-tab active inline-flex items-center" aria-selected="true" data-testid="invest-tab-calculator">Investment calculator</span>
      </div>
      <div><p className="bz-eyebrow">Investment calculator</p><h1 className="bz-h1">What this purchase costs you</h1>
        <p className="bz-muted mt-1">Prefilled with the asking price of {p.locality ? `your last property` : "the sample property"}. Every input is an assumption you can change.</p></div>
      <div className="grid gap-5 lg:grid-cols-[380px_1fr]">
        <Card testid="invest-inputs-card" className="min-w-0">
          <h2 className="bz-h2">Your assumptions</h2>
          <div className="mt-3 grid grid-cols-2 gap-3">
            {FIELDS.map((x) => (
              <label key={x.k} className={`bz-label ${x.k === "price" || x.k === "monthly_rent" ? "col-span-2" : ""}`}>{x.label}{x.suffix ? ` (${x.suffix})` : ""}
                <input className="bz-input bz-num mt-1" type="number" inputMode="decimal" min={0} step={x.step} value={f[x.k]} onChange={set(x.k)} placeholder={x.k === "monthly_rent" ? "e.g. 22000" : undefined} data-testid={`invest-input-${x.k.replace(/_/g, "-")}`} />
                {x.k === "price" && Number(f.price) > 0 && <span className="bz-muted bz-num mt-1 block text-xs normal-case">{inrShort(Number(f.price))}</span>}
              </label>))}
          </div>
        </Card>
        <div className="min-w-0 space-y-5">
          <SlowNotice show={slow} />
          {q.error && <ErrorBox msg={errMsg(q.error)} />}
          {!r && q.isLoading && <Card><Skel h={24} /><Skel h={80} className="mt-3" /></Card>}
          {r && (<>
            <div className={`grid grid-cols-2 gap-3 md:grid-cols-3 ${q.isFetching ? "opacity-75" : ""}`} data-testid="invest-results">
              <Card testid="invest-result-emi"><p className="bz-label">EMI per month</p><p className="bz-num mt-1 text-xl font-semibold text-[#1E2A4A]"><CountUp value={r.emi_per_month} format={inrFull} /></p><p className="bz-muted bz-num mt-1 text-xs">Loan {inrShort(r.loan_amount)}</p></Card>
              <Card testid="invest-result-upfront"><p className="bz-label">Upfront cost</p><p className="bz-num mt-1 text-xl font-semibold text-[#1E2A4A]"><CountUp value={r.upfront_cost} format={inrShort} /></p><p className="bz-muted mt-1 text-xs">Down payment + stamp duty + registration</p></Card>
              <Card testid="invest-result-holding"><p className="bz-label">Holding cost per year</p><p className="bz-num mt-1 text-xl font-semibold text-[#1E2A4A]"><CountUp value={r.holding_cost_per_year} format={inrShort} /></p><p className="bz-muted mt-1 text-xs">Maintenance and tax</p></Card>
              <Card testid="invest-result-gross-yield"><p className="bz-label">Gross yield</p><p className="bz-num mt-1 text-xl font-semibold text-[#16A34A]">{rent ? <CountUp value={r.gross_yield_pct ?? 0} format={(v) => pct(v)} /> : "Not available"}</p><p className="bz-muted mt-1 text-xs">{rent ? "Annual rent ÷ price" : "Add monthly rent"}</p></Card>
              <Card testid="invest-result-net-yield"><p className="bz-label">Net yield</p><p className="bz-num mt-1 text-xl font-semibold text-[#1E2A4A]">{rent ? <CountUp value={r.net_yield_pct ?? 0} format={(v) => pct(v)} /> : "Not available"}</p><p className="bz-muted mt-1 text-xs">{rent ? "After holding costs" : "Add monthly rent"}</p></Card>
              <Card testid="invest-result-rent-needed"><p className="bz-label">Rent needed for target</p><p className="bz-num mt-1 text-xl font-semibold text-[#B45309]">{inrFull(r.required_annual_rent_for_target_gross_yield / 12)} / mo</p><p className="bz-muted bz-num mt-1 text-xs">For {pct(Number(f.target_gross_yield_pct))} gross yield</p></Card>
            </div>
            <Card testid="invest-scenarios-card">
              <h2 className="bz-h2">Scenarios over <span className="bz-num">{f.horizon_years || "–"}</span> years</h2>
              <p className="mt-1 text-sm font-medium text-[#B45309]" data-testid="invest-scenarios-note">Scenarios use your assumptions, not forecasts.</p>
              <div className="mt-3 overflow-x-auto">
                <table className="bz-table w-full text-sm" data-testid="invest-scenarios-table">
                  <thead><tr><th className="text-left">Scenario</th><th>Growth / yr (edit)</th><th>Value after period</th><th>Gain before loan interest</th><th>Return on price</th></tr></thead>
                  <tbody>{(["conservative", "base", "optimistic"] as const).map((s) => { const sc = r.scenarios[s]; const key = `appreciation_${s}_pct`; return (
                    <tr key={s}><td className="font-medium capitalize">{s}</td>
                      <td><input className="bz-input bz-num w-20 text-center" type="number" step={0.5} value={f[key]} onChange={set(key)} aria-label={`${s} growth per year`} data-testid={`invest-growth-${s}`} /></td>
                      <td className="bz-num text-center">{inrShort(sc.value_after_horizon)}</td>
                      <td className={`bz-num text-center ${sc.net_gain_before_loan_interest < 0 ? "text-[#DC2626]" : "text-[#16A34A]"}`}>{inrShort(sc.net_gain_before_loan_interest)}</td>
                      <td className="bz-num text-center">{pct(sc.roi_on_price_pct)}</td></tr>); })}</tbody>
                </table>
              </div>
              <p className="bz-muted mt-3 text-xs">{r.note}</p>
            </Card>
          </>)}
        </div>
      </div>
    </div>
  );
}
