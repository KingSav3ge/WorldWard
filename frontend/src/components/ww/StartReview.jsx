import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";

export const StartReview = ({ review, entry, busy, onBack, onConfirm }) => {
  const [ok, setOk] = useState(false);
  const r = review.readiness;
  const slice = r.status === "supported_slice";
  return (
    <section className="space-y-6 bg-tome gold-frame p-6 sm:p-8" data-testid="start-review">
      <p className="tactical-label">Start-mode review · from the engine</p>
      <h2 className="font-heading text-3xl text-parchment" data-testid="start-review-name">{review.name}</h2>
      <dl className="grid sm:grid-cols-2 gap-x-6 gap-y-2 text-sm">
        <dt className="text-dust">Starting point</dt><dd className="text-parchment">{entry.year} · {entry.title}</dd>
        <dt className="text-dust">Character</dt><dd className="text-parchment">{review.character.name || review.character.actor_id} ({review.character.kind === "new" ? "new person" : "recorded person"})</dd>
        <dt className="text-dust">Opening</dt><dd className="text-parchment">{review.opening?.title || "Reference only"}</dd>
      </dl>
      <div className={`border p-4 ${slice ? "border-emerald/40" : "border-gold/40"}`} data-testid="start-review-readiness">
        <p className="font-heading text-parchment">{slice ? "Supported local slice" : "Declaration / reference only"}</p>
        {slice ? (
          <>
            <p className="text-sm text-ash mt-1">{r.action_count} listed actions and {r.process_start_count} process starts are offered. Each is an attempt the engine checks when you confirm it.</p>
            <ul className="mt-2 text-sm text-parchment list-disc pl-5">{(r.action_titles || []).map((t) => <li key={t}>{t}</li>)}</ul>
          </>
        ) : <p className="text-sm text-ash mt-1">This start offers no executable actions. You can record exact intent; it stays unresolved and no time passes.</p>}
        {r.general_freeform_resolution === false && <p className="text-xs text-dust mt-2">Freeform writing is recorded as intent, never resolved by AI.</p>}
      </div>
      {review.character.background && <p className="text-sm text-ash"><span className="tactical-label mr-2">Testimony</span>{review.character.background}</p>}
      {!slice && (
        <label className="flex items-center gap-3 text-sm text-ash"><Checkbox checked={ok} onCheckedChange={(v) => setOk(!!v)} data-testid="start-review-declaration-confirm" />I understand this start is reference / declaration only.</label>
      )}
      <div className="flex flex-wrap gap-3">
        <Button disabled={busy || (!slice && !ok)} onClick={onConfirm} className="font-heading tracking-widest" data-testid="start-confirm-button">{busy ? "Starting…" : "Confirm and begin"}</Button>
        <Button variant="outline" className="border-line" disabled={busy} onClick={onBack} data-testid="start-review-back">Back to choices</Button>
      </div>
    </section>
  );
};
