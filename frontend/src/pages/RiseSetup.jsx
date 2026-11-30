import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { api, errMsg } from "@/lib/api";
import { newRid, readLocal, writeLocal } from "@/lib/ww";
import { LAST_PLAY_KEY } from "@/components/AppShell";
import { CreationModePicker } from "@/components/CreationModePicker";
import { RiseReview } from "@/components/ww/RiseReview";

const PENDING = "ww-rise-pending";
const DEFAULTS = { name: "", founder_name: "", household_name: "", settlement_name: "Fernhold", region_name: "Greywater Reach", date_label: "Spring, Year 1",
  company: "solo", permission: "seek", supplies: "basic", offer_profile: "", needs_profile: "" };
const SELECTS = {
  company: [["solo", "Solo founder"], ["sibling", "Founder and adult sibling Rowan"], ["two_households", "Founder and an independent Mira household"]],
  permission: [["seek", "Seek a grant during play"], ["held", "Arrive with an accepted limited grant"]],
  supplies: [["basic", "Basic · 12 grain, 6 timber, 1 axe"], ["stocked", "Stocked · 20 grain, 9 timber, 1 axe"]],
  offer_profile: [["", "No stock offers"], ["founder-household-offer-v1", "Allow reviewed household offer attempts"]],
};

export default function RiseSetup() {
  const navigate = useNavigate();
  const [mode, setMode] = useState(null);
  const [step, setStep] = useState(0);
  const [d, setD] = useState(DEFAULTS);
  const [review, setReview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(readLocal(PENDING));
  const set = (k) => (e) => setD({ ...d, [k]: e.target.value });

  const filled = () => {
    const f = d.founder_name.trim();
    return { ...d, household_name: d.household_name.trim() || `${f} household`, name: d.name.trim() || `The Rise of ${f}` };
  };
  const preview = async () => {
    if (!d.founder_name.trim()) return toast.error("Name your founder first");
    const v = filled();
    const { name, ...choices } = { ...v, template_id: "R00" };
    if (!choices.offer_profile) delete choices.offer_profile;
    if (!choices.needs_profile) delete choices.needs_profile;
    setBusy(true);
    try { const { data } = await api.post("/ww/rise/preview", { choices }); setReview({ ...data, name }); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const create = async (payload) => {
    setBusy(true); writeLocal(PENDING, payload); setPending(payload);
    try {
      const { data } = await api.post("/ww/rise/create", payload);
      writeLocal(PENDING, null);
      localStorage.setItem(LAST_PLAY_KEY, data.campaign_id);
      navigate(`/play/${data.campaign_id}`);
    } catch (e) {
      if (e?.response?.status && e.response.status < 500) { writeLocal(PENDING, null); setPending(null); }
      toast.error(errMsg(e, "No reply from the engine. Your request is kept; retry it.")); setBusy(false);
    }
  };

  const input = (k, label, ph) => (
    <label key={k} className="block space-y-1.5"><span className="tactical-label">{label}</span>
      <Input value={d[k]} onChange={set(k)} placeholder={ph} maxLength={k === "name" ? 100 : 80} className="bg-tome border-line" data-testid={`rise-${k.replace("_", "-")}-input`} /></label>
  );
  const select = (k, label) => (
    <label key={k} className="block space-y-1.5"><span className="tactical-label">{label}</span>
      <select value={d[k]} onChange={set(k)} className="w-full h-10 bg-tome border border-line px-3 text-parchment" data-testid={`rise-${k.replace("_", "-")}-select`}>
        {SELECTS[k].map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>
  );
  const needs = (
    <div className="flex items-start gap-3 border border-line p-4" data-testid="rise-needs-toggle-row">
      <Switch checked={d.needs_profile === "rise-needs-2"} onCheckedChange={(v) => setD({ ...d, needs_profile: v ? "rise-needs-2" : "" })} data-testid="rise-needs-switch" />
      <div><p className="text-parchment">Ordinary needs (updated in 3.5.1)</p>
        <p className="text-xs text-dust">Unfed people cannot work until fed; four hours of work requires rest; Steward Elin may lend grain after a shortfall in return for footpath upkeep. She checks every day: upkeep overdue by two days suspends shelter building until it is done. A timber bundle carried across the ford counts as an hour of upkeep, but hungry or tired you may lose it. Adds: feed household, rest, request relief, path upkeep, carry timber across the ford.</p></div>
    </div>
  );
  const groups = [
    ["Founder & household", [input("founder_name", "Founder name", "e.g. Ada"), input("household_name", "Household name", "e.g. Ada's household")]],
    ["Place & date", [input("settlement_name", "Settlement name"), input("region_name", "Fictional region"), input("date_label", "Fictional opening date")]],
    ["Company & permission", [select("company", "Starting company"), select("permission", "Founding permission")]],
    ["Means & optional rules", [select("supplies", "Founder-household supplies"), select("offer_profile", "Household offers"), needs, input("name", "Campaign name", "The Rise of …")]],
  ];
  const btn = <Button disabled={busy || !d.founder_name.trim()} onClick={preview} className="w-full h-12 font-heading tracking-widest" data-testid="rise-review-button">{busy ? "Asking the engine…" : "Review starting facts"}</Button>;

  const body = () => {
    if (pending && !review) return (
      <div className="space-y-4 border border-gold/40 p-6" data-testid="rise-pending">
        <p className="font-heading text-parchment">A founding request is waiting for confirmation</p>
        <div className="flex gap-3"><Button disabled={busy} onClick={() => create(pending)} data-testid="rise-pending-retry">Check / retry saved request</Button>
          <Button variant="outline" className="border-line" onClick={() => { writeLocal(PENDING, null); setPending(null); }} data-testid="rise-pending-discard">Discard</Button></div>
      </div>
    );
    if (review) return <RiseReview r={review} busy={busy} onBack={() => setReview(null)}
      onConfirm={() => create({ name: review.name, choices: review.choices, review_digest: review.review_digest, request_id: newRid(), creation_mode: mode })} />;
    if (!mode) return <CreationModePicker onPick={setMode} />;
    if (mode === "quick") return <div className="space-y-6" data-testid="creation-quick">{input("founder_name", "Founder name", "e.g. Ada")}{needs}<p className="text-xs text-dust">Solo founder, basic supplies, seeking permission in play. You review every fact before starting.</p>{btn}</div>;
    if (mode === "guided") {
      const [title, fields] = groups[step];
      return (
        <div className="space-y-6" data-testid="creation-guided">
          <div className="flex gap-1">{groups.map((_, i) => <span key={i} className={`h-1 flex-1 ${i <= step ? "bg-gold" : "bg-line"}`} />)}</div>
          <p className="tactical-label" data-testid="guided-step-label">Step {step + 1} of {groups.length} · {title}</p>
          <div className="space-y-4">{fields}</div>
          <div className="flex gap-3">
            <Button variant="outline" className="border-line" disabled={step === 0} onClick={() => setStep(step - 1)} data-testid="guided-back-button"><ArrowLeft size={14} className="mr-2" />Back</Button>
            {step < groups.length - 1 && <Button disabled={step === 0 && !d.founder_name.trim()} onClick={() => setStep(step + 1)} data-testid="guided-next-button">Next<ArrowRight size={14} className="ml-2" /></Button>}
          </div>
          {step === groups.length - 1 && btn}
        </div>
      );
    }
    return <div className="space-y-8" data-testid="creation-detailed">{groups.map(([t, fs]) => <section key={t} className="space-y-3"><p className="tactical-label">{t}</p><div className="grid sm:grid-cols-2 gap-4">{fs}</div></section>)}{btn}</div>;
  };

  return (
    <div data-theme="settlement" className="themed min-h-screen" data-testid="rise-setup-page">
      <div className="relative z-10 mx-auto max-w-[1000px] px-4 sm:px-8 py-12">
        <p className="tactical-label mb-3">The Rise of… You · fictional start</p>
        <h1 className="font-heading text-4xl sm:text-5xl text-parchment mb-3">A place to begin</h1>
        <p className="font-prose text-lg text-ash mb-10 max-w-3xl">Choose your founder and starting means. Nothing is saved until you review and confirm. Other households keep their own goods and choices.</p>
        {body()}
      </div>
    </div>
  );
}
