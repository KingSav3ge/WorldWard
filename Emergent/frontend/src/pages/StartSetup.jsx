import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";
import { newRid, readLocal, writeLocal } from "@/lib/ww";
import { LAST_PLAY_KEY } from "@/components/AppShell";
import { CreationModePicker, MODES } from "@/components/CreationModePicker";
import { StartReview } from "@/components/ww/StartReview";

const PENDING = "ww-create-pending";
const F = ({ label, children, hint }) => (
  <label className="block space-y-1.5"><span className="tactical-label">{label}</span>{children}{hint && <span className="block text-xs text-dust">{hint}</span>}</label>
);
const Choice = ({ active, onClick, title, body, testid }) => (
  <button type="button" onClick={onClick} data-testid={testid}
    className={`text-left p-4 border transition-colors w-full ${active ? "border-gold bg-gold/5" : "border-line hover:border-gold/40"}`}>
    <p className="font-heading text-parchment">{title}</p>{body && <p className="text-sm text-ash mt-1">{body}</p>}
  </button>
);

export default function StartSetup() {
  const { entryId } = useParams();
  const navigate = useNavigate();
  const { data: o, error } = useQuery({ queryKey: ["ww-options", entryId], queryFn: () => api.get(`/ww/starts/${entryId}/options`).then((r) => r.data), retry: 1 });
  const [mode, setMode] = useState(null);
  const [step, setStep] = useState(0);
  const [f, setF] = useState({ kind: "new", name: "", species: "human", background: "", opening: "", actor: "", campaign: "", origin: "", family: "", aspiration: "" });
  const [review, setReview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(readLocal(PENDING));
  const set = (k) => (e) => setF({ ...f, [k]: e?.target ? e.target.value : e });

  const eligible = useMemo(() => (o?.characters || []).filter((c) => c.eligible), [o]);
  const openings = f.kind === "new" ? (o?.playable_openings || []) : (o?.existing_character_openings || []).filter((x) => x.actor_id === f.actor);
  useEffect(() => { if (o && !f.opening && o.playable_openings?.length) setF((p) => ({ ...p, opening: o.playable_openings[0].id, actor: eligible[0]?.id || "" })); }, [o]); // eslint-disable-line

  if (error) return <p className="p-12 text-crimson" data-testid="start-error">{errMsg(error)}</p>;
  if (!o) return <p className="p-12 tactical-label">Asking the engine for this start…</p>;

  const who = f.kind === "new" ? f.name.trim() : eligible.find((c) => c.id === f.actor)?.name;
  const character = () => {
    if (f.kind === "existing") return { kind: "existing", actor_id: f.actor, ...(f.opening ? { opening_id: f.opening } : {}) };
    const c = { kind: "new", name: f.name.trim(), species: f.species.trim() || "human", background: f.background, ...(f.opening ? { opening_id: f.opening } : {}) };
    if (mode === "detailed") {
      if (f.origin.trim()) c.identity = { origin: f.origin.trim() };
      if (f.family.trim()) c.life_path = { family: f.family.trim() };
      if (f.aspiration.trim()) c.career = { aspiration: f.aspiration.trim() };
    }
    return c;
  };

  const check = async () => {
    if (!who) return toast.error("Choose who you will play first");
    setBusy(true);
    const ch = character();
    const params = { selection_digest: o.selection_digest, starting_scenario_id: o.default_scenario_id || "individual", character_kind: ch.kind,
      ...(ch.kind === "new" ? { species: ch.species } : { actor_id: ch.actor_id }), ...(ch.opening_id ? { opening_id: ch.opening_id } : {}) };
    try {
      const { data } = await api.get(`/ww/starts/${entryId}/preview`, { params });
      setReview({ readiness: data, character: ch, who, name: (f.campaign.trim() || `${who} · ${o.entry.year}`).slice(0, 100), opening: openings.find((x) => x.id === f.opening) });
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };

  const create = async (payload) => {
    setBusy(true);
    writeLocal(PENDING, payload); setPending(payload);
    try {
      const { data } = await api.post(`/ww/starts/${payload.entry_id}/create`, payload);
      writeLocal(PENDING, null); setPending(null);
      if (data.host_status === "trashed") { toast("That request already made a campaign, now in Trash"); return navigate("/campaigns"); }
      localStorage.setItem(LAST_PLAY_KEY, data.campaign_id);
      navigate(`/play/${data.campaign_id}`);
    } catch (e) {
      if (e?.response?.status && e.response.status < 500) { writeLocal(PENDING, null); setPending(null); }
      toast.error(errMsg(e, "No reply from the engine. Your request is kept; retry it."));
      setBusy(false);
    }
  };
  const confirm = () => create({ entry_id: entryId, name: review.name, starting_scenario_id: o.default_scenario_id || "individual",
    selection_digest: o.selection_digest, character: review.character, request_id: newRid(), creation_mode: mode });

  const kindField = (
    <div className="grid gap-3">
      {o.character_creation_allowed && <Choice active={f.kind === "new"} onClick={() => setF({ ...f, kind: "new", opening: o.playable_openings?.[0]?.id || "" })} testid="start-kind-new" title="Create your own person" body="A new individual. Your background is testimony, not proof." />}
      {eligible.length > 0 && <Choice active={f.kind === "existing"} onClick={() => setF({ ...f, kind: "existing", actor: f.actor || eligible[0].id, opening: "" })} testid="start-kind-existing" title="Play a recorded person" body="Keeps their recorded identity. Only offered contexts add playable actions." />}
      {f.kind === "existing" && (
        <select value={f.actor} onChange={(e) => setF({ ...f, actor: e.target.value, opening: "" })} className="h-11 bg-tome border border-line px-3 text-parchment" data-testid="start-existing-select">
          {eligible.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      )}
    </div>
  );
  const identityField = f.kind === "new" ? (
    <div className="space-y-4">
      <F label="Name"><Input value={f.name} onChange={set("name")} placeholder="e.g. Will atte Wode" className="h-12 bg-tome border-line font-prose text-xl" data-testid="start-name-input" /></F>
      {mode !== "quick" && <F label="Species"><Input value={f.species} onChange={set("species")} className="bg-tome border-line" data-testid="start-species-input" /></F>}
      {mode !== "quick" && <F label="Background (testimony)" hint="The world hears this as your account. It grants no skills, goods or rank.">
        <Textarea value={f.background} onChange={set("background")} rows={3} className="bg-tome border-line font-prose" data-testid="start-background-input" /></F>}
      {mode === "detailed" && [["origin", "Identity & origin"], ["family", "Family"], ["aspiration", "Career aspiration"]].map(([k, l]) => (
        <F key={k} label={l}><Input value={f[k]} onChange={set(k)} className="bg-tome border-line" data-testid={`start-${k}-input`} /></F>))}
    </div>
  ) : <p className="text-sm text-ash">{eligible.find((c) => c.id === f.actor)?.eligibility_reason || "Recorded identity is preserved."}</p>;
  const openingField = (
    <div className="grid gap-3" data-testid="start-opening-list">
      {openings.map((x) => <Choice key={x.id} active={f.opening === x.id} onClick={() => setF({ ...f, opening: x.id })} testid={`start-opening-${x.id}`} title={x.title} body={x.description} />)}
      <Choice active={!f.opening} onClick={() => setF({ ...f, opening: "" })} testid="start-opening-none" title="Reference only" body="No authored situation. You can record intent, but no listed actions are added." />
    </div>
  );
  const nameField = <F label="Campaign name"><Input value={f.campaign} onChange={set("campaign")} placeholder={`${who || "Your story"} · ${o.entry.year}`} className="bg-tome border-line" data-testid="start-campaign-input" /></F>;

  const steps = [["Who you play", kindField], ["Identity", identityField], ["How to begin", openingField], ["Name the campaign", nameField]];
  const reviewBtn = <Button disabled={busy || !who} onClick={check} className="w-full h-12 font-heading tracking-widest" data-testid="start-review-button">{busy ? "Asking the engine…" : "Review this start"}</Button>;

  const body = () => {
    if (pending) return (
      <div className="space-y-4 border border-gold/40 p-6" data-testid="start-pending">
        <p className="font-heading text-parchment">A start request is waiting for confirmation</p>
        <p className="text-sm text-ash">Retry the same request to recover its campaign. Nothing new will be created.</p>
        <div className="flex gap-3"><Button disabled={busy} onClick={() => create(pending)} data-testid="start-pending-retry">Check / retry saved request</Button>
          <Button variant="outline" className="border-line" onClick={() => { writeLocal(PENDING, null); setPending(null); }} data-testid="start-pending-discard">Discard</Button></div>
      </div>
    );
    if (review) return <StartReview review={review} entry={o.entry} busy={busy} onBack={() => setReview(null)} onConfirm={confirm} />;
    if (!mode) return <CreationModePicker onPick={setMode} />;
    if (mode === "quick") return <div className="space-y-8" data-testid="creation-quick">{f.kind === "new" ? identityField : kindField}{openings.length > 0 && openingField}{reviewBtn}</div>;
    if (mode === "guided") {
      const [title, field] = steps[step];
      return (
        <div className="space-y-6" data-testid="creation-guided">
          <div className="flex gap-1">{steps.map((_, i) => <span key={i} className={`h-1 flex-1 ${i <= step ? "bg-gold" : "bg-line"}`} />)}</div>
          <p className="tactical-label" data-testid="guided-step-label">Step {step + 1} of {steps.length} · {title}</p>
          {field}
          <div className="flex gap-3">
            <Button variant="outline" className="border-line" disabled={step === 0} onClick={() => setStep(step - 1)} data-testid="guided-back-button"><ArrowLeft size={14} className="mr-2" />Back</Button>
            {step < steps.length - 1 && <Button disabled={step === 1 && !who} onClick={() => setStep(step + 1)} data-testid="guided-next-button">Next<ArrowRight size={14} className="ml-2" /></Button>}
          </div>
          {step === steps.length - 1 && reviewBtn}
        </div>
      );
    }
    return <div className="space-y-8" data-testid="creation-detailed">{steps.map(([t, fld]) => <section key={t} className="space-y-3"><p className="tactical-label">{t}</p>{fld}</section>)}{reviewBtn}</div>;
  };

  return (
    <div data-theme="manuscript" className="themed min-h-screen" data-testid="start-setup-page">
      <div className="relative z-10 mx-auto max-w-[1000px] px-4 sm:px-8 py-12">
        <p className="tactical-label mb-3">{o.entry.campaign_title} · {o.as_of?.label || o.entry.opening_date}</p>
        <div className="flex flex-wrap items-end gap-4 mb-3">
          <h1 className="font-heading text-4xl sm:text-5xl text-parchment">{o.entry.year}: {o.entry.title}</h1>
          {mode && !review && <span className="tactical-label pb-2" data-testid="creation-mode-current">{MODES.find((m) => m.id === mode)?.label} setup
            <button onClick={() => { setMode(null); setStep(0); }} className="ml-3 text-gold normal-case" data-testid="creation-mode-change">Change</button></span>}
        </div>
        <p className="font-prose text-lg text-ash mb-10 max-w-3xl">{o.entry.description}</p>
        {body()}
      </div>
    </div>
  );
}
