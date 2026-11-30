import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";
import { newRid, readLocal, writeLocal } from "@/lib/ww";
import { StoryFeed } from "@/components/ww/StoryFeed";
import { Composer } from "@/components/ww/Composer";
import { CommunicationPanel } from "@/components/ww/CommunicationPanel";
import { ProcessPanel } from "@/components/ww/ProcessPanel";
import { ReviewDialog } from "@/components/ww/ReviewDialog";
import { SidePanel } from "@/components/ww/SidePanel";
import { LAST_PLAY_KEY } from "@/components/AppShell";

const DONE = ["completed_successfully", "completed_unsuccessfully", "declared_not_resolved"];

export default function Play() {
  const { pid: cid } = useParams();
  const qc = useQueryClient();
  const draftKey = `ww-draft:${cid}`, pendingKey = `ww-pending:${cid}`;
  const { data, error, refetch } = useQuery({ queryKey: ["ww-campaign", cid], queryFn: () => api.get(`/ww/campaigns/${cid}`).then((r) => r.data) });
  const { data: results = [], refetch: refetchResults } = useQuery({ queryKey: ["ww-results", cid], queryFn: () => api.get(`/ww/campaigns/${cid}/results`).then((r) => r.data) });
  const [draft, setDraftState] = useState(readLocal(draftKey)?.text || "");
  const [capId, setCapId] = useState("");
  const [review, setReview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(readLocal(pendingKey));
  const setDraft = (t) => { setDraftState(t); writeLocal(draftKey, { text: t }); };
  useEffect(() => { localStorage.setItem(LAST_PLAY_KEY, cid); }, [cid]);
  useEffect(() => {
    const beat = () => { if (document.visibilityState === "visible") api.post("/ww/heartbeat").catch(() => {}); };
    beat();
    const t = setInterval(beat, 60000);
    return () => clearInterval(t);
  }, []);

  if (error) return <p className="p-12 text-crimson" data-testid="play-error">{errMsg(error)}</p>;
  if (!data) return <p className="p-12 tactical-label">Opening the campaign…</p>;
  const { meta, view } = data;
  if (!view) return (
    <div className="p-12 space-y-4" data-testid="play-locked"><p className="font-heading text-2xl text-parchment">This campaign is in Trash.</p>
      <Link to="/campaigns" className="text-gold">Restore it from your campaigns →</Link></div>
  );
  const locked = meta.status !== "active";
  const blocked = busy || locked || !!pending || !!view.pending_declaration;
  const refresh = () => { refetch(); refetchResults(); qc.invalidateQueries({ queryKey: ["ww-campaigns"] }); };

  const prepare = async (family, body, meta2, variant) => {
    setBusy(true);
    try {
      const { data: packet } = await api.post(`/ww/campaigns/${cid}/engine/${family}/prepare`, { actor: view.actor_id, revision: view.revision, request_id: newRid(), ...body },
        { params: variant ? { variant } : undefined });
      if (packet.status !== "prepared") throw new Error(`The engine marked this ${packet.status}. Review again.`);
      setReview({ family, packet, ...meta2 });
    } catch (e) { toast.error(e.response ? errMsg(e) : e.message); } finally { setBusy(false); }
  };
  const execute = async (job) => {
    setBusy(true); writeLocal(pendingKey, job); setPending(job);
    try {
      const { data: res } = await api.post(`/ww/campaigns/${cid}/engine/${job.family}/${job.op || "execute"}`, job.body, { timeout: 90000 });
      if (job.op === "status" && !DONE.includes(res.status)) throw Object.assign(new Error(`This request is ${res.status}. Review a fresh attempt.`), { final: true });
      writeLocal(pendingKey, null); setPending(null); setReview(null);
      if (job.family === "intent") setDraft("");
      setCapId("");
      toast.success(res.status === "completed_unsuccessfully" ? "Engine result recorded: not achieved" : "Engine result recorded");
      refresh();
    } catch (e) {
      const status = e?.response?.status;
      if (e.final || (status && status < 500)) { writeLocal(pendingKey, null); setPending(null); setReview(null); refresh(); }
      else setReview(null);
      toast.error(status && status < 500 ? errMsg(e) : e.final ? e.message : "No reply from the engine. Your request is kept; recover it below.");
    } finally { setBusy(false); }
  };
  const confirm = () => execute({ family: review.family, body: { actor: view.actor_id, request_id: review.packet.request_id, explicitly_accepted: true } });
  const recover = () => execute({ family: pending.family, op: "status", body: { actor: pending.body.actor, request_id: pending.body.request_id } });
  const withdrawDeclaration = async () => {
    setBusy(true);
    try {
      await api.post(`/ww/campaigns/${cid}/withdraw-declaration`, { actor: view.actor_id, revision: view.revision, request_id: newRid(), action_request_id: view.pending_declaration.request_id });
      toast.success("Recorded intent withdrawn"); refresh();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };

  const reviewIntent = () => {
    const cap = view.intent_control.capabilities.find((c) => c.capability_id === capId);
    prepare("intent", { view_token: view.intent_control.view_token, intention: draft, capability_id: capId }, {
      title: cap?.title || "Your attempt",
      description: cap?.operation_id === "record_player_action" ? "This records your exact intent. It does not resolve an action and no time passes." : `Character: ${view.character?.name || view.actor_id}. Listed attempt from the engine.`,
    });
  };
  const reviewSpeech = ({ termsText, ...b }) => prepare("communication", { view_token: view.communication_control.view_token, ...b },
    { title: `${b.command[0].toUpperCase()}${b.command.slice(1)} · to ${b.recipient}`, terms: termsText,
      description: ["offer", "counteroffer"].includes(b.command) ? "This proposes terms only. No goods move and no one consents until the engine records it." : "Your exact words are recorded as testimony." },
    view.communication_control.intent_schema_version === "irgs-supported-intent-1" ? "intent" : undefined);
  const reviewProcess = (p, command, details, intention) => prepare("process", { view_token: view.process_control.view_token, command, process_id: p.received.process_id, details, intention },
    { title: `${command} · ${p.title || p.received.kind || "process"}`, description: "A completed phase can leave the process unfinished. The engine checks control and rules on confirmation." });

  return (
    <div data-theme={meta.theme} className="themed min-h-screen" data-testid="play-page">
      <div className="relative z-10 mx-auto max-w-[1400px] px-4 sm:px-8 py-10 grid lg:grid-cols-12 gap-10">
        <main className="lg:col-span-8 space-y-10">
          <header className="space-y-2">
            <p className="tactical-label">{meta.entry_title}</p>
            <h1 className="font-heading text-4xl sm:text-5xl text-parchment" data-testid="play-scene-title">{view.scene?.title || view.settlement?.camp?.name || meta.name}</h1>
            <p className="font-prose text-lg text-ash">{view.scene?.description?.value}</p>
            {locked && <p className="text-crimson text-sm" data-testid="play-archived-note">This campaign is {meta.status}. Restore it on the Campaigns page to act.</p>}
          </header>
          <StoryFeed cid={cid} view={view} results={results} onChange={refetchResults} />
          {pending && (
            <div className="border border-gold/50 p-4 space-y-2" data-testid="play-pending">
              <p className="text-parchment">A confirmed request has no reply yet.</p>
              <p className="text-xs text-dust">Recovering returns the engine's original result; it never repeats the action.</p>
              <Button disabled={busy} onClick={recover} data-testid="play-recover-button">Check / retry saved request</Button>
            </div>
          )}
          {view.pending_declaration && (
            <div className="border border-gold/40 p-4 space-y-2" data-testid="play-pending-declaration">
              <p className="text-sm text-gold">Recorded intent · unresolved: “{view.pending_declaration.declaration}”</p>
              <p className="text-xs text-dust">The engine holds other choices until you withdraw this declaration. Withdrawing commits nothing else.</p>
              <Button size="sm" variant="outline" className="border-line" disabled={busy} onClick={withdrawDeclaration} data-testid="play-withdraw-declaration">Withdraw recorded intent</Button>
            </div>
          )}
          <Composer cid={cid} view={view} draft={draft} setDraft={setDraft} capId={capId} setCapId={setCapId} onReview={reviewIntent} blocked={blocked} />
          <CommunicationPanel view={view} blocked={blocked} onPrepare={reviewSpeech} />
          <ProcessPanel view={view} blocked={blocked} onPrepare={reviewProcess} />
        </main>
        <div className="lg:col-span-4"><SidePanel cid={cid} meta={meta} view={view} onPortrait={refetch} /></div>
      </div>
      <ReviewDialog review={review} busy={busy} onConfirm={confirm} onWithdraw={() => setReview(null)}
        onEdit={() => { if (review.family === "intent") setDraft(review.packet.intention); setReview(null); }} />
    </div>
  );
}
