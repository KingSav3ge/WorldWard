import { WWCampaignList } from "@/components/WWCampaignList";

const Shelf = ({ title, note, filter }) => (
  <section className="space-y-4">
    <h2 className="font-heading text-base md:text-lg text-parchment">{title}</h2>
    <p className="text-sm text-dust -mt-2">{note}</p>
    <WWCampaignList filter={filter} empty={<p className="text-xs text-dust" data-testid={`ww-empty-${filter}`}>Nothing here.</p>} />
  </section>
);

export default function Campaigns() {
  return (
    <div className="mx-auto max-w-[1200px] px-4 sm:px-8 py-12 space-y-12" data-testid="campaigns-page">
      <div className="max-w-3xl">
        <p className="tactical-label mb-3">Saves & housekeeping</p>
        <h1 className="font-heading text-4xl sm:text-5xl text-parchment">Your campaigns</h1>
        <p className="font-prose text-lg text-ash mt-4">The engine saves each campaign after every confirmed action. If a reply is lost, the play screen can recover the original result.</p>
      </div>
      <Shelf title="Active" note="Continue where the engine last recorded you." filter="active" />
      <Shelf title="Archived" note="Paused. Restore to play again." filter="archived" />
      <Shelf title="Trash" note="Held by the engine's Trash. Restore it, or delete it forever." filter="trashed" />
    </div>
  );
}
