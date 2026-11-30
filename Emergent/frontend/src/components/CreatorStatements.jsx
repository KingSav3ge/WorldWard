import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";

const download = async (month, fmt) => {
  try {
    const { data } = await api.get(`/creators/statements/${month}.${fmt}`, { responseType: "blob" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(data);
    a.download = `worldward-creator-statement-${month}.${fmt}`;
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (e) { toast.error(errMsg(e, "Download failed")); }
};

export const CreatorStatements = () => {
  const { data = [] } = useQuery({ queryKey: ["creator-statements"], queryFn: () => api.get("/creators/statements").then((r) => r.data) });
  return (
    <section className="space-y-4" data-testid="creator-statements">
      <h2 className="font-heading text-base md:text-lg text-parchment">Monthly statements</h2>
      {!data.length && <p className="text-sm text-dust">No sales yet.</p>}
      {data.map((m) => (
        <article key={m.month} className="border border-line p-4 space-y-3" data-testid={`creator-statement-${m.month}`}>
          <div className="flex flex-wrap items-center gap-4">
            <p className="font-heading text-parchment flex-1">{new Date(`${m.month}-01T00:00:00`).toLocaleDateString(undefined, { month: "long", year: "numeric" })}</p>
            <span className="text-sm text-ash">{m.sales.length} sales · gross ${m.gross.toFixed(2)}</span>
            <span className="text-sm text-gold font-mono">your share ${m.share.toFixed(2)}</span>
            <span className="text-sm text-emerald font-mono">paid out ${m.paid_out.toFixed(2)}</span>
            <Button size="sm" variant="outline" className="border-line" onClick={() => download(m.month, "csv")} data-testid={`creator-statement-csv-${m.month}`}><Download size={12} className="mr-1" />CSV</Button>
            <Button size="sm" variant="outline" className="border-line" onClick={() => download(m.month, "pdf")} data-testid={`creator-statement-pdf-${m.month}`}><Download size={12} className="mr-1" />PDF</Button>
          </div>
          <ul className="text-xs text-dust space-y-1">
            {m.sales.map((s, i) => <li key={i}>{s.date} · {s.item} · ${s.gross.toFixed(2)} → you ${s.share.toFixed(2)}</li>)}
            {m.payouts.map((p, i) => <li key={`p${i}`} className="text-emerald">{p.date} · payout {p.amount.toFixed(2)} {p.currency} · {p.status}</li>)}
          </ul>
        </article>
      ))}
    </section>
  );
};
