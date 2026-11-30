import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";

const H = ({ children }) => <h3 className="font-heading text-lg text-parchment pt-2">{children}</h3>;

export const RiseReview = ({ r, busy, onBack, onConfirm }) => {
  const [ok, setOk] = useState(false);
  const c = r.choices, m = r.model, s = r.founder_household_stocks;
  return (
    <section className="space-y-4 bg-tome gold-frame p-6 sm:p-8 text-sm text-ash" data-testid="rise-review">
      <p className="tactical-label">Review your start · engine facts</p>
      <h2 className="font-heading text-3xl text-parchment" data-testid="rise-review-name">{r.name}</h2>
      <p>{c.founder_name} / {c.household_name} · future settlement {c.settlement_name} · {c.region_name}, {c.date_label}</p>
      <H>Company and control</H><ul className="list-disc pl-5">{r.company.map((p) => <li key={p}>{p}</li>)}</ul><p>{r.control}</p>
      <H>Permission and means</H><p>{r.permission}</p><p>{r.terms}</p>
      <p data-testid="rise-review-stocks">Your household owns {s.grain} grain portions, {s.timber} prepared timber bundles and one serviceable axe.</p><p>{r.neighbors}</p>
      {r.offer_setup && <><H>Household offers</H><p>{r.offer_setup.scope}</p><p>{r.offer_setup.notice}</p></>}
      {r.needs_setup && (
        <div data-testid="rise-review-needs"><H>Ordinary needs</H><p>{r.needs_setup.summary}</p>
          <ul className="list-disc pl-5">{r.needs_setup.limits.map((t) => <li key={t}>{t}</li>)}</ul>
          <p className="text-xs text-dust">{r.needs_setup.status} · {r.needs_setup.source_ref}</p></div>
      )}
      <H>Selected fictional procedures</H>
      <p>A walk takes {m.travel_seconds} s. A shelter needs {m.shelter_seconds} s of one person's work and {m.shelter_timber} timber bundles (axe kept as a tool) and gives {m.shelter_places} places. Every {m.provision_interval_seconds} s each member needs {m.grain_per_person} grain portion; {m.protected_seed_grain} portions are protected seed.</p>
      <p>{r.continuation}</p>
      <ul className="list-disc pl-5 text-xs text-dust">{m.limits.map((t) => <li key={t}>{t}</li>)}</ul>
      <label className="flex items-center gap-3 text-parchment pt-2"><Checkbox checked={ok} onCheckedChange={(v) => setOk(!!v)} data-testid="rise-confirm-checkbox" />I confirm these starting facts, relationships and fictional procedures.</label>
      <div className="flex flex-wrap gap-3">
        <Button disabled={busy || !ok} onClick={onConfirm} className="font-heading tracking-widest" data-testid="rise-create-button">{busy ? "Founding…" : "Start founding story"}</Button>
        <Button variant="outline" className="border-line" disabled={busy} onClick={onBack} data-testid="rise-review-back">Back to choices</Button>
      </div>
    </section>
  );
};
