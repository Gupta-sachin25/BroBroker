import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiDelete, apiGet, apiPut } from "@/lib/api";
import { authStore, downloadReport, store, errMsg, useAuth, type SavedItem } from "@/lib/bz";
import { inrShort, num, titleCase } from "@/lib/format";
import { Card, ErrorBox, Skel } from "@/components/Layout";
import { StateIllustration } from "@/components/MotionPrimitives";

type Alerts = { estimate_change_5pct: boolean; new_comparables: boolean; monthly_summary: boolean };
const ALERTS: { k: keyof Alerts; label: string }[] = [
  { k: "estimate_change_5pct", label: "Estimate changes by more than 5%" },
  { k: "new_comparables", label: "New comparable listings in this locality" },
  { k: "monthly_summary", label: "Monthly market summary" },
];
const posCls = (v?: string) => (v === "Below market" ? "bz-green" : v === "Fair" ? "bz-info" : "bz-red");

export default function Saved() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [sel, setSel] = useState<string[]>([]);
  const nav = useNavigate();
  const goCompare = () => { localStorage.setItem("bz_compare", "[]"); (saved.data || []).filter((x) => sel.includes(x.id)).forEach((x) => store.addCompare(x.inputs)); nav("/compare"); };
  const saved = useQuery({ queryKey: ["saved", user?.id], queryFn: () => apiGet<SavedItem[]>("/saved"), enabled: !!user });
  const alerts = useQuery({ queryKey: ["alerts", user?.id], queryFn: () => apiGet<{ alerts: Alerts; note: string }>("/alerts"), enabled: !!user });
  const del = useMutation({ mutationFn: (id: string) => apiDelete(`/saved/${id}`), onSuccess: () => { qc.invalidateQueries({ queryKey: ["saved"] }); toast("Removed"); }, onError: (e) => toast.error(errMsg(e)) });
  const putAlerts = useMutation({ mutationFn: (a: Alerts) => apiPut("/alerts", a), onSuccess: () => qc.invalidateQueries({ queryKey: ["alerts"] }), onError: (e) => toast.error(errMsg(e)) });

  if (!user) return (
    <div className="bz-wrap">
      <Card testid="saved-login-card" className="max-w-lg">
        <StateIllustration kind="handshake" alt="Sign in to view your saved properties" className="mb-3 h-24 w-36" />
        <h1 className="bz-h2 text-2xl">Saved properties</h1>
        <p className="bz-muted mt-2">Log in to see your shortlist, alerts and checklists.</p>
        <button className="bz-btn bz-btn-primary mt-4" onClick={authStore.openModal} data-testid="saved-login-button">Log in</button>
      </Card>
    </div>
  );

  return (
    <div className="bz-wrap space-y-5">
      <div><p className="bz-eyebrow">Saved</p><h1 className="bz-h1 mt-1 text-3xl">Saved properties and reports</h1></div>
      <div className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <Card testid="saved-shortlist-card">
          <div className="flex flex-wrap items-center justify-between gap-2"><div><h2 className="bz-h2">Shortlist</h2><p className="bz-muted text-sm">Estimates saved to your account</p></div>
            <button className="bz-btn bz-btn-ghost" disabled={sel.length < 2 || sel.length > 3} title="Select 2 or 3 properties" onClick={goCompare} data-testid="saved-compare-button">Compare selected{sel.length ? ` (${sel.length})` : ""}</button></div>
          {saved.isLoading ? <div className="mt-3 space-y-2"><Skel h={56} /><Skel h={56} /></div> : saved.isError ? <div className="mt-3"><ErrorBox msg={errMsg(saved.error)} /></div> :
            saved.data?.length === 0 ? (
              <div className="mt-4 flex flex-col items-center rounded-2xl border border-[#F0DCC0] bg-[#FFF8EC] p-6 text-center">
                <StateIllustration kind="empty" alt="Empty shortlist illustration" className="h-24 w-36" />
                <p className="bz-muted mt-2 text-sm" data-testid="saved-empty">Nothing saved yet. Run an estimate and press Save.</p>
              </div>
            ) : (
            <ul className="mt-3 divide-y divide-[#F0DCC0]">
              {saved.data?.map((it, i) => (
                <li key={it.id} className="bz-rise flex flex-wrap items-center gap-3 py-3" style={{ animationDelay: `${Math.min(i, 7) * 45}ms` }} data-testid="saved-item">
                  <input type="checkbox" className="h-5 w-5 accent-[#F59E0B]" aria-label="Select for compare" checked={sel.includes(it.id)} onChange={(e) => setSel(e.target.checked ? [...sel, it.id] : sel.filter((x) => x !== it.id))} data-testid="saved-item-checkbox" />
                  <div className="min-w-[180px] flex-1"><p className="font-semibold text-[#2B1D0E]">{titleCase(it.inputs.locality)}, {it.inputs.city}</p>
                    <p className="bz-muted bz-num text-sm">{it.inputs.bhk} BHK · {num(it.inputs.sqft)} sq ft · Asking price {inrShort(it.inputs.asking_price)}</p></div>
                  <div className="text-right"><p className="bz-label">Model estimate</p><p className="bz-num font-semibold text-[#1E2A4A]">{inrShort(it.result?.model_estimate)}</p></div>
                  {it.result?.market_position && <span className={`bz-badge ${posCls(it.result.market_position)}`}>{it.result.market_position}</span>}
                  <div className="flex flex-wrap gap-2">
                    <button className="bz-btn bz-btn-ghost min-h-[38px] px-3 text-sm" onClick={() => downloadReport(it.inputs).catch((e) => toast.error(errMsg(e)))} data-testid="saved-item-pdf-button">Download PDF</button>
                    <a className="bz-btn bz-btn-ghost min-h-[38px] px-3 text-sm" href={`/checklist?id=${it.id}`} data-testid="saved-item-checklist-link">Checklist</a>
                    <button className="bz-btn bz-btn-danger min-h-[38px] px-3 text-sm" onClick={() => del.mutate(it.id)} data-testid="saved-item-delete-button">Delete</button>
                  </div>
                </li>))}
            </ul>)}
        </Card>
        <div className="space-y-4">
          <Card testid="saved-alerts-card">
            <h2 className="bz-h2">Alerts</h2>
            {alerts.isLoading ? <div className="mt-3 space-y-2"><Skel /><Skel /><Skel /></div> : alerts.isError ? <p className="bz-muted mt-2 text-sm">Not available: {errMsg(alerts.error)}</p> : (
              <ul className="mt-3 space-y-2">{ALERTS.map((a) => (
                <li key={a.k}><label className="flex min-h-[44px] cursor-pointer items-center justify-between gap-3 text-sm text-[#2B1D0E]"><span>{a.label}</span>
                  <input type="checkbox" role="switch" className="h-5 w-9 accent-[#F59E0B]" checked={!!alerts.data?.alerts[a.k]} disabled={putAlerts.isPending}
                    onChange={(e) => putAlerts.mutate({ ...alerts.data!.alerts, [a.k]: e.target.checked })} data-testid={`saved-alert-${a.k}`} /></label></li>))}</ul>)}
            <p className="bz-muted mt-2 text-xs">Alerts are preferences; they send when new data is loaded.</p>
          </Card>
          <Card testid="saved-report-preview-card">
            <h2 className="bz-h2">PDF report</h2><span className="bz-badge bz-amber mt-1">Not an official valuation</span>
            <p className="bz-muted mt-2 text-sm">Each report includes: the model estimate and 80% range, verdict and reasons, how the estimate was built (assumptions labelled), comparable asking-price listings, the locality price distribution and the limits.</p>
          </Card>
        </div>
      </div>
    </div>
  );
}
