import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { elapsedLabel } from "@/lib/ww";

const Proc = ({ p, blocked, onPrepare }) => {
  const [secs, setSecs] = useState("60");
  const r = p.received || {};
  return (
    <li className="border border-line p-3 text-sm space-y-2" data-testid={`process-${r.process_id}`}>
      <p className="text-parchment">{p.title || r.title || r.kind || "Process"} <span className="tactical-label ml-2">{p.status || r.status}</span></p>
      {(r.worked_seconds != null || r.remaining_seconds != null) && <p className="text-xs text-dust">Received progress: {elapsedLabel(r.worked_seconds || 0)} worked · {elapsedLabel(r.remaining_seconds || 0)} remaining</p>}
      <div className="flex flex-wrap items-center gap-2">
        {(p.commands || []).map((c) => c === "advance" ? (
          <span key={c} className="flex items-center gap-2">
            <Input value={secs} onChange={(e) => setSecs(e.target.value.replace(/\D/g, ""))} className="w-20 h-8 bg-tome border-line" data-testid={`process-seconds-${r.process_id}`} />
            <Button size="sm" variant="outline" className="border-line" disabled={blocked || !(Number(secs) > 0)} data-testid={`process-advance-${r.process_id}`}
              onClick={() => onPrepare(p, "advance", { seconds: Number(secs) }, `Advance this process by ${secs} seconds.`)}>Advance</Button>
          </span>
        ) : (
          <Button key={c} size="sm" variant="outline" className="border-line capitalize" disabled={blocked} data-testid={`process-${c}-${r.process_id}`}
            onClick={() => onPrepare(p, c, {}, `${c[0].toUpperCase()}${c.slice(1)} this process.`)}>{c}</Button>
        ))}
      </div>
    </li>
  );
};

export const ProcessPanel = ({ view, blocked, onPrepare }) => {
  const list = view.process_control?.processes || [];
  if (!list.length) return null;
  return (
    <section className="space-y-3" data-testid="process-panel">
      <p className="tactical-label">Ongoing work · pause, resume or advance by an exact number of seconds</p>
      <ul className="space-y-2">{list.map((p, i) => <Proc key={p.received?.process_id || i} p={p} blocked={blocked} onPrepare={onPrepare} />)}</ul>
    </section>
  );
};
