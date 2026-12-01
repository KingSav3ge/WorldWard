import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Clapperboard, Feather, ImageIcon, Volume2 } from "lucide-react";
import { Switch } from "@/components/ui/switch";
import { api, errMsg, fileUrl } from "@/lib/api";
import { elapsedLabel, STATUS_LABEL } from "@/lib/ww";
import { playAudio, useVoicePref } from "@/lib/voice";

const play = async (text) => {
  try {
    const { data } = await api.post("/voice/tts", { text, engine: "openai", voice: "fable" }, { timeout: 90000 });
    await playAudio(data.audio_base64);
  } catch (e) {
    // Browsers may block sound that starts without a tap; say so instead of failing silently.
    toast.error(e?.name === "NotAllowedError" ? "Your browser blocked automatic sound. Tap Read aloud once to allow it." : errMsg(e, "Read-aloud is unavailable"));
  }
};

// Reads each newly recorded engine result aloud; results already on screen are never re-read.
const useAutoRead = (results, on) => {
  const seen = useRef(null);
  useEffect(() => {
    const ids = results.map((r) => r.request_id);
    if (seen.current === null) { seen.current = new Set(ids); return; }
    const fresh = results.filter((r) => !seen.current.has(r.request_id));
    ids.forEach((id) => seen.current.add(id));
    if (on && fresh.length) play(fresh.map((r) => r.text).join("\n\n"));
  }, [results, on]);
};

const AutoReadToggle = ({ on, setOn }) => (
  <label className="flex items-center gap-3 text-xs text-dust cursor-pointer" data-testid="auto-read-toggle-label">
    <Switch checked={on} onCheckedChange={setOn} data-testid="auto-read-toggle" />
    <Volume2 size={13} className={on ? "text-gold" : ""} /> Read new results aloud
  </label>
);

const Tool = ({ onClick, icon: Icon, label, busy, testid }) => (
  <button onClick={onClick} disabled={busy} data-testid={testid} className="inline-flex items-center gap-1.5 text-xs text-dust hover:text-gold disabled:opacity-50 transition-colors">
    <Icon size={12} /> {busy ? "Working…" : label}
  </button>
);

const Animate = ({ cid, r, onChange }) => {
  const [style, setStyle] = useState("painted");
  const [job, setJob] = useState(null);
  useEffect(() => {
    if (!job) return undefined;
    const t = setInterval(async () => {
      try {
        const { data } = await api.get(`/ww/video-jobs/${job}`);
        if (data.status === "done") { clearInterval(t); setJob(null); toast.success("Your moment is animated"); onChange(); }
        if (data.status === "failed") { clearInterval(t); setJob(null); toast.error(data.error); }
      } catch { /* keep polling */ }
    }, 6000);
    return () => clearInterval(t);
  }, [job, onChange]);
  const start = async () => {
    try {
      const { data } = await api.post(`/ww/campaigns/${cid}/results/${r.request_id}/animate`, { style });
      if (data.status === "done") onChange(); else { setJob(data.job_id); toast("Animating… this takes a minute or two"); }
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <span className="inline-flex items-center gap-2" data-testid={`feed-animate-row-${r.request_id}`}>
      <select value={style} onChange={(e) => setStyle(e.target.value)} disabled={!!job} className="h-7 bg-tome border border-line text-xs text-ash px-1" data-testid={`feed-animate-style-${r.request_id}`}>
        <option value="painted">Painted</option><option value="cinematic">Cinematic</option>
      </select>
      <Tool onClick={start} icon={Clapperboard} label="Animate (Narrator Plan)" busy={!!job} testid={`feed-animate-${r.request_id}`} />
    </span>
  );
};

const ResultEntry = ({ cid, r, onChange }) => {
  const [busy, setBusy] = useState(null);
  const run = async (kind) => {
    setBusy(kind);
    try { await api.post(`/ww/campaigns/${cid}/results/${r.request_id}/${kind}`, {}, { timeout: 150000 }); onChange(); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(null); }
  };
  return (
    <article className="space-y-3 animate-in fade-in slide-in-from-bottom-1" data-testid={`feed-result-${r.request_id}`}>
      {r.declaration && <p className="text-sm text-dust italic border-l-2 border-line pl-3"><span className="tactical-label not-italic mr-2">Your attempt</span>{r.declaration}</p>}
      <div className="border-l-2 border-gold/60 pl-4">
        <p className="tactical-label mb-1" data-testid={`feed-result-label-${r.request_id}`}>{STATUS_LABEL[r.status] || "Engine result"}{r.elapsed?.seconds != null ? ` · ${elapsedLabel(r.elapsed.after_seconds ?? r.elapsed.seconds)} elapsed` : ""}</p>
        <p className="font-prose text-lg text-parchment whitespace-pre-line">{r.text}</p>
      </div>
      {r.video_url && <video src={fileUrl(r.video_url)} controls playsInline loop className="w-full max-w-xl aspect-video gold-frame bg-void" data-testid={`feed-video-${r.request_id}`} />}
      {r.image_url && !r.video_url && <img src={fileUrl(r.image_url)} alt="" className="w-full max-w-xl aspect-[3/2] object-cover gold-frame" data-testid={`feed-image-${r.request_id}`} />}
      {r.narration && (
        <div className="bg-surface/40 border border-line p-4" data-testid={`feed-narration-${r.request_id}`}>
          <p className="tactical-label !text-arcane mb-1">AI narration · not engine fact</p>
          <p className="font-prose text-lg text-ash whitespace-pre-line">{r.narration}</p>
        </div>
      )}
      <div className="flex flex-wrap gap-4">
        {!r.narration && <Tool onClick={() => run("narrate")} icon={Feather} label="Narrate (AI)" busy={busy === "narrate"} testid={`feed-narrate-${r.request_id}`} />}
        <Tool onClick={() => play(r.narration || r.text)} icon={Volume2} label="Read aloud" testid={`feed-read-${r.request_id}`} />
        {r.image_url && !r.video_url && <Animate cid={cid} r={r} onChange={onChange} />}
        {!r.image_url && <Tool onClick={() => run("paint")} icon={ImageIcon} label="Paint this moment" busy={busy === "paint"} testid={`feed-paint-${r.request_id}`} />}
      </div>
    </article>
  );
};

export const StoryFeed = ({ cid, view, results, onChange }) => {
  const blocks = view.opening?.blocks || [];
  const receipts = view.settlement?.receipts || [];
  const [autoRead, setAutoRead] = useVoicePref("autoRead", false);
  useAutoRead(results, autoRead);
  return (
    <div className="space-y-8" data-testid="story-feed" aria-label="Your story, oldest to newest">
      <AutoReadToggle on={autoRead} setOn={setAutoRead} />
      {(blocks.length > 0 || receipts.length > 0) && (
        <section className="space-y-2" data-testid="feed-opening">
          <p className="tactical-label">Opening · received records</p>
          {blocks.map((b, i) => <p key={i} className="font-prose text-lg text-ash whitespace-pre-line">{b.text}</p>)}
          {receipts.map((x, i) => <p key={`r${i}`} className="font-prose text-lg text-ash whitespace-pre-line">{typeof x === "string" ? x : x.text || x.summary}</p>)}
        </section>
      )}
      {results.map((r) => <ResultEntry key={r.request_id} cid={cid} r={r} onChange={onChange} />)}
    </div>
  );
};
