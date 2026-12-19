import { useSearchParams, Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiGet, apiPut } from "@/lib/api";
import { authStore, errMsg, useAuth, type SavedItem } from "@/lib/bz";
import type { ChecklistResp } from "@/lib/bz3";
import { inrShort, titleCase } from "@/lib/format";
import { Card, ErrorBox, Skel } from "@/components/Layout";
import { StateIllustration } from "@/components/MotionPrimitives";

const BEFORE: { group: string; items: [string, string][] }[] = [
  { group: "Project & regulatory", items: [["rera_registration", "Check project RERA registration on the official state portal"], ["sanctioned_plan", "Confirm sanctioned plan and building approvals"], ["completion_certificate", "Check completion / occupancy certificate where applicable"]] },
  { group: "Title & encumbrance", items: [["lawyer_title_review", "Ask an independent lawyer to review title chain"], ["encumbrance_certificate", "Obtain an encumbrance certificate / search"], ["litigation_check", "Check pending litigation and ownership claims"]] },
  { group: "Payments & possession", items: [["property_tax_utility_dues", "Confirm property tax, utility and society dues"], ["sale_agreement_review", "Review sale agreement, payment schedule and possession date"], ["loan_mortgage_release", "Verify loan, mortgage release and original documents"]] },
];
const DOCS: [string, string][] = [
  ["doc_sale_deed", "Sale deed / title documents"], ["doc_property_tax_receipts", "Latest property tax receipts"], ["doc_building_plan", "Approved building plan"],
  ["doc_rera_details", "RERA details (if applicable)"], ["doc_encumbrance_certificate", "Encumbrance certificate"], ["doc_noc_society_dues", "NOC / society dues status"],
  ["doc_loan_release_papers", "Loan and mortgage release papers"], ["doc_identity_authority", "Identity and authority documents"],
];

export default function Checklist() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const saved = useQuery({ queryKey: ["saved", user?.id], queryFn: () => apiGet<SavedItem[]>("/saved"), enabled: !!user });
  const id = params.get("id") || saved.data?.[0]?.id || "";
  const cl = useQuery({ queryKey: ["checklist", id], queryFn: () => apiGet<ChecklistResp>(`/checklist/${id}`), enabled: !!user && !!id });
  const put = useMutation({
    mutationFn: (items: Record<string, boolean>) => apiPut<ChecklistResp>(`/checklist/${id}`, { items }),
    onMutate: (items) => { qc.setQueryData<ChecklistResp>(["checklist", id], (d) => d && { ...d, items: { ...d.items, ...items }, done: Object.values({ ...d.items, ...items }).filter(Boolean).length }); },
    onSuccess: (d) => qc.setQueryData(["checklist", id], d),
    onError: (e) => { toast.error(errMsg(e)); qc.invalidateQueries({ queryKey: ["checklist", id] }); },
  });
  const c = cl.data;
  const box = ([k, label]: [string, string]) => (
    <label key={k} className="flex min-h-[44px] cursor-pointer items-start gap-3 rounded-xl px-2.5 py-2 transition-colors hover:bg-[#FEF3C7]/60">
      <input type="checkbox" className="mt-0.5 h-5 w-5 shrink-0 accent-[#F59E0B]" checked={!!c?.items[k]} onChange={(e) => put.mutate({ [k]: e.target.checked })} data-testid={`checklist-item-${k.replace(/_/g, "-")}`} />
      <span className={`text-sm transition-opacity ${c?.items[k] ? "text-[#7A6650] line-through opacity-80" : "text-[#2B1D0E]"}`}>{label}</span>
    </label>);

  return (
    <div className="bz-wrap space-y-5 py-8">
      <div><p className="bz-eyebrow">Saved · Checklist</p><h1 className="bz-h1">Home-buying checklist</h1>
        <p className="bz-muted mt-1">A practical due-diligence workspace. Checklist items are reminders, not legal verification.</p></div>
      {!user ? (
        <Card className="max-w-lg">
          <StateIllustration kind="handshake" alt="Sign in to access checklist" className="mb-3 h-24 w-36" />
          <p className="text-sm text-[#2B1D0E]">Log in to use the checklist for a saved property.</p>
          <button className="bz-btn bz-btn-primary mt-3" onClick={authStore.openModal} data-testid="checklist-login-button">Log in</button>
        </Card>
      ) : saved.isLoading ? <Card><Skel h={60} /></Card> : saved.error ? <ErrorBox msg={errMsg(saved.error)} />
        : (saved.data || []).length === 0 ? (
          <Card testid="checklist-no-saved" className="flex flex-col items-center p-6 text-center">
            <StateIllustration kind="empty" alt="No saved properties for checklist" className="h-24 w-36" />
            <p className="mt-2 text-sm text-[#2B1D0E]">The checklist needs a saved property. <Link to="/valuation" className="font-semibold text-[#B45309] underline">Run a valuation</Link> and tap Save.</p>
          </Card>
        ) : (<>
          <Card>
            <div className="flex flex-wrap items-end justify-between gap-4">
              <label className="bz-label min-w-[240px] flex-1">Saved property
                <select className="bz-input mt-1" value={id} onChange={(e) => setParams({ id: e.target.value })} data-testid="checklist-property-select">
                  {saved.data!.map((s) => <option key={s.id} value={s.id}>{s.label || `${titleCase(s.inputs.locality)}, ${s.inputs.city}`} · Asking price {inrShort(s.inputs.asking_price)}</option>)}
                </select></label>
              {c && (
                <div className="min-w-[200px]">
                  <p className="bz-num text-sm font-semibold text-[#1E2A4A]" data-testid="checklist-progress">{c.done} of {c.total} done</p>
                  <div className="mt-1.5 h-2.5 overflow-hidden rounded-full bg-[#F5E7D2]">
                    <div
                      className="h-2.5 rounded-full bg-gradient-to-r from-[#F59E0B] to-[#F97316]"
                      style={{
                        width: "100%",
                        transformOrigin: "left center",
                        transform: `scaleX(${c.total ? c.done / c.total : 0})`,
                        transition: "transform 340ms cubic-bezier(.2,.8,.2,1)",
                      }}
                    />
                  </div>
                </div>
              )}
            </div>
          </Card>
          {cl.isLoading ? <Card><Skel h={200} /></Card> : cl.error ? <ErrorBox msg={errMsg(cl.error)} /> : c && (
            <div className="grid gap-5 lg:grid-cols-2">
              <Card testid="checklist-before-card"><h2 className="bz-h2">Before you pay or sign</h2>
                {BEFORE.map((g) => <div key={g.group} className="mt-3"><p className="bz-label text-[#B45309]">{g.group}</p>{g.items.map(box)}</div>)}</Card>
              <Card testid="checklist-docs-card"><h2 className="bz-h2">Documents to collect</h2><p className="bz-muted text-sm">Track documents and questions with your broker / lawyer</p>
                <div className="mt-3">{DOCS.map(box)}</div></Card>
            </div>)}
          <div className="bz-warn-box" data-testid="checklist-disclaimer">
            <p className="font-semibold">BroBroker does not verify title, RERA status or legal clearance.</p>
            <p className="mt-1">Always verify documents with the relevant authorities and an independent property lawyer before committing. Check RERA registration on your state RERA portal: <a className="font-semibold text-[#B45309] underline" href="https://www.google.com/search?q=RERA+official+portal+my+state" target="_blank" rel="noopener noreferrer" data-testid="checklist-rera-search-link">search for your state RERA portal</a> and confirm the site is a government (.gov.in / .nic.in) domain.</p>
          </div>
        </>)}
    </div>
  );
}
