import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { ExternalLink, Settings2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";
import { GiftLink } from "@/components/GiftDialog";
import { EmailPrefs } from "@/components/EmailPrefs";

const money = (n, c = "usd") => `${(n ?? 0).toFixed(2)} ${c.toUpperCase()}`;

export default function Billing() {
  const { data } = useQuery({ queryKey: ["billing"], queryFn: () => api.get("/billing/summary").then((r) => r.data) });
  const { data: ents = [] } = useQuery({ queryKey: ["entitlements"], queryFn: () => api.get("/store/entitlements").then((r) => r.data) });
  const { data: gifts = [] } = useQuery({ queryKey: ["gifts-mine"], queryFn: () => api.get("/gifts/mine").then((r) => r.data) });
  const plan = ents.find((e) => e.kind === "subscription");
  const portal = async () => {
    try { const { data: d } = await api.post("/billing/portal", { origin_url: window.location.origin }); window.location.href = d.url; }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="mx-auto max-w-[1100px] px-4 sm:px-8 py-12 space-y-12" data-testid="billing-page">
      <div className="max-w-3xl">
        <p className="tactical-label mb-3">Billing</p>
        <h1 className="font-heading text-4xl sm:text-5xl text-parchment">Payments & invoices</h1>
      </div>
      <section className="bg-tome gold-frame p-6 space-y-3" data-testid="billing-plan">
        <p className="tactical-label">Narrator Plan</p>
        {plan ? (
          <p className="text-parchment" data-testid="billing-plan-status">{plan.active ? (plan.cancelled ? "Ends" : "Renews") : "Expired"} {plan.expires_at && new Date(plan.expires_at).toLocaleDateString()}{plan.provider === "gift" ? " · gift" : plan.provider !== "stripe" ? " · simulated" : ""}{plan.gift_days > 0 && plan.effective_expires_at ? ` · then ${plan.gift_days} gift days, until ${new Date(plan.effective_expires_at).toLocaleDateString()}` : ""}</p>
        ) : <p className="text-ash">Not subscribed.</p>}
        <Button disabled={!data?.portal_available} onClick={portal} variant="outline" className="border-gold/40" data-testid="billing-portal-button">
          <Settings2 size={14} className="mr-2" /> Change card, cancel or download invoices
        </Button>
        {!data?.portal_available && <p className="text-xs text-dust">Available after your first Stripe purchase.</p>}
      </section>
      <section className="space-y-3">
        <h2 className="font-heading text-base md:text-lg text-parchment">Invoices & receipts</h2>
        <ul className="space-y-2" data-testid="billing-invoices">
          {(data?.invoices || []).map((i) => (
            <li key={i.id} className="flex flex-wrap items-center gap-3 border-b border-line pb-2 text-sm" data-testid={`billing-invoice-${i.id}`}>
              <span className="text-parchment flex-1">{i.number || i.id} · {new Date(i.created * 1000).toLocaleDateString()}</span>
              <span className="font-mono text-ash">{money(i.total, i.currency)}</span>
              <span className="tactical-label">{i.status}</span>
              {i.url && <a href={i.url} target="_blank" rel="noreferrer" className="text-gold inline-flex items-center gap-1">View <ExternalLink size={12} /></a>}
            </li>
          ))}
          {data && !data.invoices.length && <li className="text-sm text-dust">No invoices yet.</li>}
        </ul>
      </section>
      <section className="space-y-3">
        <h2 className="font-heading text-base md:text-lg text-parchment">Gifts you bought</h2>
        <ul className="space-y-3" data-testid="billing-gifts">
          {gifts.map((g) => (
            <li key={g.gift_code} className="border-b border-line pb-3 text-sm space-y-2" data-testid={`billing-gift-${g.gift_code}`}>
              <p className="text-parchment">{g.title}{g.months ? ` · ${g.months} mo` : ""}{g.recipient_name ? ` for ${g.recipient_name}` : ""} <span className="tactical-label ml-2">{g.status}</span></p>
              {g.status === "unclaimed" && <GiftLink code={g.gift_code} compact />}
            </li>
          ))}
          {!gifts.length && <li className="text-sm text-dust">No gifts yet. Use the Gift button in the Store.</li>}
        </ul>
      </section>
      <section className="space-y-3">
        <h2 className="font-heading text-base md:text-lg text-parchment">Card payments</h2>
        <ul className="space-y-2" data-testid="billing-payments">
          {(data?.payments || []).map((p) => (
            <li key={p.session_id} className="flex gap-3 border-b border-line pb-2 text-sm">
              <span className="text-parchment flex-1">{p.title}</span>
              <span className="font-mono text-ash">{money(p.amount_total)}{p.tax ? ` (tax ${money(p.tax)})` : ""}</span>
              <span className="tactical-label" data-testid={`billing-payment-status-${p.session_id}`}>{{ paid: "Paid", refunded: "Refunded", partially_refunded: "Partly refunded" }[p.payment_status] || p.payment_status}{p.refunded_amount ? ` · ${money(p.refunded_amount)} back` : ""}</span>
            </li>
          ))}
          {data && !data.payments.length && <li className="text-sm text-dust">No card payments yet.</li>}
        </ul>
      </section>
      <EmailPrefs />
    </div>
  );
}
