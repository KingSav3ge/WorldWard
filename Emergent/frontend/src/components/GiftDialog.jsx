import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, Gift } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api, errMsg } from "@/lib/api";

export const GiftLink = ({ code, compact }) => {
  const url = `${window.location.origin}/gift/${code}`;
  const copy = async () => { try { await navigator.clipboard.writeText(url); toast.success("Gift link copied"); } catch { toast(url); } };
  return (
    <div className={`flex items-center gap-2 ${compact ? "" : "justify-center"}`} data-testid="gift-link">
      <code className="text-xs bg-void/60 border border-line px-2 py-1 text-gold truncate max-w-[18rem]" data-testid="gift-link-url">{url}</code>
      <Button size="sm" variant="outline" className="border-line" onClick={copy} data-testid="gift-link-copy"><Copy size={12} className="mr-1" />Copy</Button>
    </div>
  );
};

export const GiftDialog = ({ item, onClose }) => {
  const [months, setMonths] = useState(1);
  const [name, setName] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const { data: prices } = useQuery({ queryKey: ["gift-prices"], queryFn: () => api.get("/gifts/prices").then((r) => r.data) });
  const plan = item?.kind === "subscription";
  const price = plan ? prices?.months.find((m) => m.months === months)?.price : item?.price;

  const pay = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/payments/checkout", { item_id: item.id, origin_url: window.location.origin, gift: true,
        months, recipient_name: name, message });
      window.location.href = data.checkout_url;
    } catch (e) { toast.error(errMsg(e, "Checkout could not start")); setBusy(false); }
  };

  return (
    <Dialog open={!!item} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-tome border-gold/30" data-testid="gift-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading text-parchment flex items-center gap-2"><Gift size={18} className="text-gold" />Gift {item?.title}</DialogTitle>
          <DialogDescription className="text-ash">You pay once by card. Afterwards you get a gift link to send your friend however you like.</DialogDescription>
        </DialogHeader>
        {plan && (
          <div className="grid grid-cols-3 gap-2" data-testid="gift-months">
            {(prices?.months || []).map((m) => (
              <button key={m.months} onClick={() => setMonths(m.months)} data-testid={`gift-months-${m.months}`}
                className={`p-2 border text-left transition-colors ${months === m.months ? "border-gold bg-gold/5" : "border-line hover:border-gold/40"}`}>
                <p className="text-parchment text-sm">{m.months} month{m.months > 1 ? "s" : ""}</p>
                <p className="font-mono text-xs text-gold">${m.price.toFixed(2)}{m.discount ? ` · ${m.discount}% off` : ""}</p>
              </button>
            ))}
          </div>
        )}
        {plan && <p className="text-[11px] text-dust">A gifted plan does not renew. It ends after the chosen months.</p>}
        <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={60} placeholder="Friend's name (optional)" className="bg-void/40 border-line" data-testid="gift-recipient-input" />
        <Textarea value={message} onChange={(e) => setMessage(e.target.value)} maxLength={300} rows={2} placeholder="A short message (optional)" className="bg-void/40 border-line" data-testid="gift-message-input" />
        <Button disabled={busy || price == null} onClick={pay} className="w-full h-11" data-testid="gift-pay-button">
          {busy ? "Opening checkout…" : `Pay $${(price ?? 0).toFixed(2)} by card (Stripe)`}
        </Button>
      </DialogContent>
    </Dialog>
  );
};
