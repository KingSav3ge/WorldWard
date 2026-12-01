import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { ChevronDown, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { ConceptLibrary } from "@/components/ConceptLibrary";
import { WWCampaignList } from "@/components/WWCampaignList";
import { WhatsNew } from "@/components/WhatsNew";
import { ReleaseNotesArchive } from "@/components/ReleaseNotesArchive";
import { useAuth } from "@/context/AuthContext";

const StartCard = ({ theme, cover, eyebrow, title, body, note, cta, onClick, testid, i }) => (
  <motion.article data-theme={theme} initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.1 }}
    className="group bg-tome gold-frame overflow-hidden flex flex-col hover-glow" data-testid={testid}>
    <div className="relative h-56 overflow-hidden">
      <img src={cover} alt="" className="h-full w-full object-cover group-hover:scale-105 transition-transform duration-700" />
      <div className="absolute inset-0 bg-gradient-to-t from-tome via-tome/30 to-transparent" />
      <span className="absolute top-3 left-3 tactical-label bg-void/80 px-2 py-1 border border-emerald/40 !text-emerald">Playable on the engine</span>
    </div>
    <div className="p-6 flex flex-col gap-3 flex-1">
      <p className="tactical-label">{eyebrow}</p>
      <h3 className="font-heading text-2xl text-parchment">{title}</h3>
      <p className="font-prose text-lg text-ash leading-relaxed flex-1">{body}</p>
      <p className="text-xs text-dust">{note}</p>
      <Button className="mt-2 font-heading tracking-widest" onClick={onClick} data-testid={`${testid}-begin`}><Play size={14} className="mr-2" />{cta}</Button>
    </div>
  </motion.article>
);

const CenturyReferences = ({ campaign }) => {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const total = campaign.periods.reduce((a, p) => a + p.entries.length, 0);
  return (
    <section className="border-t border-line pt-10 space-y-5" data-testid="century-references">
      <button onClick={() => setOpen(!open)} className="flex items-center gap-3 text-left" data-testid="century-references-toggle">
        <h2 className="font-heading text-base md:text-lg text-parchment">{campaign.title}: {total} dated starts</h2>
        <ChevronDown size={16} className={`text-gold transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      <p className="text-sm text-ash max-w-3xl">{campaign.summary}</p>
      {open && campaign.periods.map((p) => (
        <div key={p.id} className="space-y-2">
          <p className="tactical-label">{p.name} · {p.range}</p>
          <ul className="grid md:grid-cols-2 gap-2">
            {p.entries.map((e) => (
              <li key={e.id} className="flex items-start gap-3 border border-line p-3 bg-tome/50" data-testid={`century-entry-${e.id}`}>
                <span className="font-mono text-gold text-sm w-12 shrink-0">{e.year}</span>
                <div className="min-w-0 flex-1">
                  <p className="text-parchment text-sm">{e.title}</p>
                  <p className="text-xs text-dust line-clamp-2">{e.description}</p>
                </div>
                {e.playable && <button onClick={() => navigate(`/start/${e.id}`)} className="text-xs text-gold shrink-0" data-testid={`century-entry-start-${e.id}`}>Review start</button>}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
};

export default function Library() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { data, isLoading, isError } = useQuery({ queryKey: ["ww-library"], queryFn: () => api.get("/ww/library").then((r) => r.data), retry: 2 });
  const hyw = data?.historical?.find((c) => c.id === "hundred-years-war");
  const worlds = (data?.historical || []).filter((c) => c.launch_capability === "reference_only");
  const e1415 = useMemo(() => hyw?.periods.flatMap((p) => p.entries).find((e) => e.year === 1415), [hyw]);
  const rise = data?.rise?.templates?.find((t) => t.id === "R00");

  return (
    <div className="mx-auto max-w-[1600px] px-4 sm:px-8 py-12 space-y-16">
      <section className="max-w-3xl">
        <p className="tactical-label mb-4">The Content Library</p>
        <h1 className="font-heading text-4xl sm:text-5xl lg:text-6xl text-parchment">Choose where your story begins</h1>
        <p className="font-prose text-xl text-ash mt-5">Every action you take is checked and recorded by the Fulcrum Engine. AI only helps you read and choose.</p>
        {data?.build && <p className="mt-3 text-xs font-mono text-dust flex items-center gap-3" data-testid="engine-build-label">WorldWard {data.build.edition} · {data.build.classification?.replace("_", "-")}<ReleaseNotesArchive /></p>}
        {data?.refresh?.state === "failed" && <p className="mt-2 text-xs text-crimson" data-testid="engine-refresh-warning">The newest WorldWard main could not be used ({data.refresh.detail}). Still running the last version that started correctly.</p>}
      </section>

      <WhatsNew />

      <section className="space-y-4">
        <div className="flex items-center gap-4"><h2 className="font-heading text-base md:text-lg text-parchment">Your campaigns</h2>
          <Link to="/campaigns" className="ml-auto text-sm text-ash hover:text-gold" data-testid="library-manage-campaigns">Archive & Trash →</Link></div>
        <WWCampaignList filter="active" empty={<p className="text-sm text-dust" data-testid="ww-no-campaigns">No campaigns yet. Begin one below.</p>} />
      </section>

      {isLoading && <p className="tactical-label">Opening the engine library…</p>}
      {isError && <p className="text-crimson text-sm" data-testid="library-engine-error">The engine is starting. Reload in a moment.</p>}
      {data && (
        <section className="grid md:grid-cols-2 gap-8">
          {e1415 && <StartCard i={0} theme="manuscript" cover={data.covers.historical} testid="start-card-hyw-1415"
            eyebrow={`${hyw.title} · ${e1415.opening_date}`} title={`${e1415.year}: ${e1415.title}`} body={e1415.description}
            note="Openings: the embarkation quay (four variants, including the 180-second deadline), Henry V, John of Lancaster and other recorded people."
            cta="Set up this start" onClick={() => navigate(`/start/${e1415.id}`)} />}
          {rise && <StartCard i={1} theme="settlement" cover={data.covers.rise} testid="start-card-rise"
            eyebrow="The Rise of… You · fictional founding" title={rise.title} body={rise.summary}
            note="Optional needs profile: hunger, fatigue and Steward Elin's grain relief with its footpath duty."
            cta="Set up a founding" onClick={() => navigate("/rise")} />}
        </section>
      )}
      {hyw && <CenturyReferences campaign={hyw} />}
      {worlds.length > 0 && (
        <section className="border-t border-line pt-10 space-y-4" data-testid="reference-worlds">
          <h2 className="font-heading text-base md:text-lg text-parchment">Worlds in development</h2>
          <div className="grid md:grid-cols-2 gap-5">
            {worlds.map((w) => (
              <article key={w.id} className="bg-tome gold-frame p-5 space-y-2" data-testid={`reference-world-${w.id}`}>
                <p className="tactical-label">{w.period} · not yet playable</p>
                <h3 className="font-heading text-xl text-parchment">{w.title}</h3>
                <p className="text-sm text-ash">{w.summary}</p>
                <p className="text-xs text-dust">{w.readiness}</p>
              </article>
            ))}
          </div>
        </section>
      )}
      {user && <ConceptLibrary isAdmin={user.role === "admin"} />}
    </div>
  );
}
