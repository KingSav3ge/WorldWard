import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";

export const AdminRefunds = () => {
  const qc = useQueryClient();
  const { data = [] } = useQuery({ queryKey: ["admin-payments"], queryFn: () => api.get("/admin/payments").then((r) => r.data) });
  const refund = async (p) => {
    if (!window.confirm(`Refund $${p.suggested_refund.toFixed(2)} of $${p.amount.toFixed(2)} for "${p.title}"? Access to the item ends; the creator keeps their share.`)) return;
    try {
      const { data: r } = await api.post(`/admin/payments/${p.session_id}/refund`);
      toast.success(`Refunded $${r.refunded.toFixed(2)}`);
      qc.invalidateQueries({ queryKey: ["admin-payments"] });
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <section className="space-y-4 border-t border-line pt-10" data-testid="admin-refunds">
      <h2 className="font-heading text-base md:text-lg text-parchment">Admin · refunds</h2>
      <p className="text-xs text-dust">Refund = price minus 20% for each full hour played since the purchase. The studio covers refunds; creators keep their 80%.</p>
      <ul className="space-y-2">
        {data.map((p) => (
          <li key={p.session_id} className="flex flex-wrap items-center gap-3 border-b border-line pb-2 text-sm" data-testid={`admin-refund-row-${p.session_id}`}>
            <span className="text-parchment flex-1 min-w-[12rem]">{p.title}{p.gift ? " (gift)" : ""} · {p.buyer}</span>
            <span className="font-mono text-ash">${p.amount.toFixed(2)}</span>
            <span className="text-xs text-dust" data-testid={`admin-refund-hours-${p.session_id}`}>{p.hours_played} h played</span>
            {p.status === "paid" ? (
              <Button size="sm" variant="outline" className="border-crimson/50 text-crimson" disabled={p.suggested_refund <= 0}
                onClick={() => refund(p)} data-testid={`admin-refund-btn-${p.session_id}`}>
                {p.suggested_refund > 0 ? `Refund $${p.suggested_refund.toFixed(2)}` : "No refund due"}</Button>
            ) : <span className="tactical-label">{p.status.replace("_", " ")} · ${p.refunded_amount.toFixed(2)}</span>}
          </li>
        ))}
        {!data.length && <li className="text-sm text-dust">No card payments yet.</li>}
      </ul>
    </section>
  );
};
