import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errMsg } from "@/lib/api";

const RefundRow = ({ p, onDone }) => {
  const [amount, setAmount] = useState(p.suggested_refund > 0 ? p.suggested_refund.toFixed(2) : "");
  const first = p.status === "paid";
  const value = parseFloat(amount);
  const valid = !Number.isNaN(value) && value <= p.remaining && (first ? value >= 0 : value > 0);
  const refund = async () => {
    const note = first ? " Access to the item ends;" : "";
    if (!window.confirm(`Refund $${value.toFixed(2)} of $${p.amount.toFixed(2)} for "${p.title}"?${note} The creator keeps their share.`)) return;
    try {
      const { data: r } = await api.post(`/admin/payments/${p.session_id}/refund`, { amount: value });
      toast.success(`Refunded $${r.refunded.toFixed(2)} (total $${r.refunded_total.toFixed(2)})`);
      onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <li className="flex flex-wrap items-center gap-3 border-b border-line pb-2 text-sm" data-testid={`admin-refund-row-${p.session_id}`}>
      <span className="text-parchment flex-1 min-w-[12rem]">{p.title}{p.gift ? " (gift)" : ""} · {p.buyer}</span>
      <span className="font-mono text-ash">${p.amount.toFixed(2)}</span>
      <span className="text-xs text-dust" data-testid={`admin-refund-hours-${p.session_id}`}>{p.hours_played} h played</span>
      {!first && <span className="tactical-label" data-testid={`admin-refund-status-${p.session_id}`}>{p.refunded_amount > 0 ? `${p.status.replace("_", " ")} · $${p.refunded_amount.toFixed(2)}` : "access ended · no refund yet"}</span>}
      {p.refundable ? (
        <span className="flex items-center gap-2">
          <Input type="number" step="0.01" min="0" max={p.remaining} value={amount} onChange={(e) => setAmount(e.target.value)}
            className="w-24 h-8 font-mono" data-testid={`admin-refund-amount-${p.session_id}`} />
          <Button size="sm" variant="outline" className="border-crimson/50 text-crimson" disabled={!valid}
            onClick={refund} data-testid={`admin-refund-btn-${p.session_id}`}>{first ? "Refund" : "Refund more"}</Button>
          <span className="text-[11px] text-dust">up to ${p.remaining.toFixed(2)}</span>
        </span>
      ) : first ? null : <span className="text-[11px] text-dust">fully refunded</span>}
    </li>
  );
};

export const AdminRefunds = () => {
  const qc = useQueryClient();
  const { data = [] } = useQuery({ queryKey: ["admin-payments"], queryFn: () => api.get("/admin/payments").then((r) => r.data) });
  return (
    <section className="space-y-4 border-t border-line pt-10" data-testid="admin-refunds">
      <h2 className="font-heading text-base md:text-lg text-parchment">Admin · refunds</h2>
      <p className="text-xs text-dust">Suggested refund = price minus 20% for each full hour played since the purchase, less anything already refunded. You can change the amount, up to what is left. The studio covers refunds; creators keep their 80%.</p>
      <ul className="space-y-2">
        {data.map((p) => <RefundRow key={`${p.session_id}-${p.refunded_amount}`} p={p} onDone={() => qc.invalidateQueries({ queryKey: ["admin-payments"] })} />)}
        {!data.length && <li className="text-sm text-dust">No card payments yet.</li>}
      </ul>
    </section>
  );
};
