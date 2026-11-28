import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";

export const AdminPayments = ({ items }) => {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["admin-creators"], queryFn: () => api.get("/admin/creators").then((r) => r.data) });
  if (!data) return null;
  const run = async (fn, ok) => { try { await fn(); toast.success(ok); qc.invalidateQueries({ queryKey: ["admin-creators"] }); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <section className="space-y-5 border-t border-line pt-10" data-testid="admin-payments">
      <h2 className="font-heading text-base md:text-lg text-parchment">Admin · Stripe & creators</h2>
      {data.key_problem === "publishable" && <p className="text-sm text-crimson border border-crimson/40 p-3" data-testid="admin-stripe-key-problem">The saved Stripe key is a publishable key. Replace it with your secret key (Manage → Secrets → STRIPE_API_KEY). Until then, checkout runs on the shared test key.</p>}
      {!data.full_account && <p className="text-sm text-crimson" data-testid="admin-stripe-shared-key">Using the shared test key: card checkout works, but creator payouts, billing management and tax need your own Stripe key.</p>}
      <div className="flex flex-wrap items-center gap-6 text-sm text-ash">
        <label className="flex items-center gap-2"><Switch checked={data.tax_enabled} disabled={!data.full_account}
          onCheckedChange={(v) => run(() => api.put("/admin/stripe/tax", { enabled: v }), v ? "Stripe calculates tax at checkout" : "Tax calculation off")} data-testid="admin-tax-switch" />
          Stripe calculates tax at checkout</label>
        {data.full_account && <span className="text-xs" data-testid="admin-tax-status">Stripe Tax: {data.tax_status === "active" ? "ready" : "not set up yet (Stripe Dashboard → Tax: head office address + registrations)"}</span>}
        {data.webhook_url && <span className="text-xs text-emerald" data-testid="admin-webhook-status">Webhook registered</span>}
        <Button size="sm" variant="outline" className="border-line" disabled={!data.full_account} data-testid="admin-webhook-button"
          onClick={() => run(() => api.post("/admin/stripe/webhook", { origin_url: window.location.origin }), "Stripe webhook registered")}>Register Stripe webhook</Button>
      </div>
      <ul className="space-y-2">
        {items.filter((i) => i.kind !== "subscription").map((i) => (
          <li key={i.id} className="flex flex-wrap items-center gap-3 border-b border-line pb-2 text-sm" data-testid={`admin-assign-row-${i.id}`}>
            <span className="text-parchment flex-1">{i.title}</span>
            <select value={data.assignments[i.id] || ""} className="h-9 bg-tome border border-line px-2 text-parchment" data-testid={`admin-assign-select-${i.id}`}
              onChange={(e) => run(() => api.put(`/admin/store/${i.id}/creator`, { creator_user_id: e.target.value || null }), "Creator assignment saved")}>
              <option value="">No creator (100% to the studio)</option>
              {data.creators.map((c) => <option key={c.user_id} value={c.user_id}>{c.name || c.email}{c.charges_enabled ? "" : " (onboarding)"}</option>)}
            </select>
          </li>
        ))}
      </ul>
      <p className="text-xs text-dust">Assigned creators get 80% of each sale once their Stripe onboarding is complete; until then the sale goes fully to the studio.</p>
    </section>
  );
};
