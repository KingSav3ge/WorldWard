import { useRef, useState } from "react";
import { toast } from "sonner";
import { Loader2, Mic, Sparkles, Square } from "lucide-react";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";
import { useRecorder } from "@/hooks/useRecorder";
import { useVoicePref, VOICE_LANGUAGES } from "@/lib/voice";

export const Composer = ({ cid, view, draft, setDraft, capId, setCapId, onReview, blocked }) => {
  const [suggesting, setSuggesting] = useState(false);
  const [hint, setHint] = useState(null);
  const [lang, setLang] = useVoicePref("language", "");
  const draftRef = useRef(draft);
  draftRef.current = draft;
  // Speech is only typed into the editable draft; the player still reviews and confirms.
  const mic = useRecorder((text) => {
    const d = draftRef.current.trim();
    if (text) setDraft(d ? `${d} ${text}` : text);
  });
  const caps = view.intent_control?.capabilities || [];
  const listed = caps.filter((c) => c.operation_id !== "record_player_action");
  const record = caps.find((c) => c.operation_id === "record_player_action");
  const pick = (c) => { setCapId(c.capability_id); setDraft(c.authored_intention || draft); setHint(null); };

  const suggest = async () => {
    setSuggesting(true);
    try {
      const { data } = await api.post(`/ww/campaigns/${cid}/suggest`, {}, { timeout: 60000 });
      const c = listed.find((x) => x.capability_id === data.capability_id);
      if (c) { pick(c); setHint(data.reason); }
    } catch (e) { toast.error(errMsg(e)); } finally { setSuggesting(false); }
  };

  return (
    <section className="space-y-5 border-t border-line pt-8" data-testid="story-decisions">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="font-heading text-lg text-parchment">Your next choice</h3>
        {listed.length > 0 && (
          <button onClick={suggest} disabled={suggesting || blocked} className="ml-auto inline-flex items-center gap-1.5 text-xs text-arcane hover:text-parchment disabled:opacity-50" data-testid="ai-suggest-button">
            <Sparkles size={13} /> {suggesting ? "Thinking…" : "Suggest a listed action (AI)"}
          </button>
        )}
      </div>
      {hint && <p className="text-xs text-arcane" data-testid="ai-suggest-reason">AI suggestion · you still review it: {hint}</p>}
      <div className="grid sm:grid-cols-2 gap-2" data-testid="listed-actions">
        {listed.map((c) => (
          <button key={c.capability_id} onClick={() => pick(c)} disabled={blocked} data-testid={`listed-action-${c.action?.action_id || c.capability_id.slice(4, 14)}`}
            className={`text-left p-3 border transition-colors disabled:opacity-50 ${capId === c.capability_id ? "border-gold bg-gold/5" : "border-line hover:border-gold/40"}`}>
            <p className="text-parchment text-sm">{c.title}</p>
            {c.authored_intention && <p className="text-xs text-dust mt-1">{c.authored_intention}</p>}
          </button>
        ))}
        {!listed.length && <p className="text-sm text-dust">The engine lists no actions here. You can still record exact intent.</p>}
      </div>
      {listed.length > 0 && <p className="text-xs text-dust -mt-2">A listed action is an attempt. The engine may still refuse it; if so, nothing changes.</p>}
      <Textarea value={draft} onChange={(e) => setDraft(e.target.value)} rows={3} maxLength={4096}
        placeholder="Describe what your character says or attempts… or press the microphone and speak" className="bg-tome border-line font-prose text-lg" data-testid="composer-textarea" />
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" variant="outline" onClick={mic.toggle} disabled={blocked || mic.state === "transcribing"}
          className={`border-line ${mic.state === "recording" ? "border-crimson text-crimson animate-pulse" : ""}`} data-testid="composer-mic-button"
          aria-label={mic.state === "recording" ? "Stop recording" : "Speak your response"}>
          {mic.state === "transcribing" ? <Loader2 size={16} className="animate-spin" /> : mic.state === "recording" ? <Square size={14} /> : <Mic size={16} />}
          <span className="ml-2 text-xs">{mic.state === "recording" ? "Stop" : mic.state === "transcribing" ? "Writing it down…" : "Speak"}</span>
        </Button>
        <select value={lang} onChange={(e) => setLang(e.target.value)} aria-label="Language you speak in" title="Language you speak in"
          className="h-10 bg-tome border border-line px-2 text-xs text-ash max-w-[11rem]" data-testid="composer-voice-language">
          {VOICE_LANGUAGES.map(([code, label]) => <option key={code || "auto"} value={code}>{code ? `Speaking ${label}` : label}</option>)}
        </select>
        <select value={capId} onChange={(e) => setCapId(e.target.value)} className="h-10 bg-tome border border-line px-3 text-sm text-parchment max-w-full" data-testid="composer-capability-select">
          <option value="">Choose an action to review…</option>
          {listed.map((c) => <option key={c.capability_id} value={c.capability_id}>{c.title}</option>)}
          {record && <option value={record.capability_id}>Record as unresolved intent</option>}
        </select>
        <Button disabled={blocked || !capId || !draft.trim()} onClick={onReview} data-testid="composer-review-button">Review attempt</Button>
        <span className="text-xs text-dust">Drafts are kept on this device.</span>
      </div>
    </section>
  );
};
