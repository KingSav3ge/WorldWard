import { useState } from "react";
import { toast } from "sonner";
import { CreditCard, Loader2 } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";

export const CheckoutDialog = ({ item, providers, onClose, onDone }) => {
  const [busy, setBusy] = useState(null);

  const stripePay = async () => {
    setBusy("stripe");
    try {
      const { data } = await api.post("/payments/checkout", { item_id: item.id, origin_url: window.location.origin });
      window.location.href = data.checkout_url;
    } catch (e) { toast.error(errMsg(e, "Checkout could not start")); setBusy(null); }
  };
  const pay = async (provider) => {
    setBusy(provider);
    try {
      await api.post("/store/checkout", { item_id: item.id, provider });
      toast.success(`${item.title} unlocked (simulated)`);
      onDone(); onClose();
    } catch (e) { toast.error(errMsg(e, "Checkout failed")); } finally { setBusy(null); }
  };

  return (
    <Dialog open={!!item} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="bg-tome border-gold/30" data-testid="store-checkout-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading text-parchment">{item?.title}</DialogTitle>
          <DialogDescription className="text-ash">Choose how you would like to pay.</DialogDescription>
        </DialogHeader>
        <Button disabled={!!busy} onClick={stripePay} className="w-full h-12 justify-between" data-testid="store-checkout-stripe-btn">
          <span className="flex items-center gap-2 font-semibold"><CreditCard size={16} /> Card (Stripe)</span>
          <span className="font-mono">{busy === "stripe" ? <Loader2 size={14} className="animate-spin" /> : `$${item?.price?.toFixed(2)} USD${item?.interval ? ` / ${item.interval}` : ""} + tax if applicable`}</span>
        </Button>
        <p className="text-[11px] text-dust -mt-1">Secure Stripe checkout. You get an emailed receipt or invoice.</p>
        <p className="text-xs font-mono uppercase tracking-widest text-crimson border border-crimson/40 px-3 py-2 mt-2" data-testid="store-checkout-test-mode-banner">
          The options below are simulated: no real charge is made.
        </p>
        <div className="space-y-3">
          {providers.map((p) => (
            <Button key={p.id} variant="outline" disabled={!!busy} onClick={() => pay(p.id)}
              className="w-full h-11 justify-between border-line hover:border-gold/60" data-testid={`store-checkout-${p.id}-btn`}>
              <span className="font-semibold">{p.label}</span>
              <span className="font-mono text-gold">{busy === p.id ? <Loader2 size={14} className="animate-spin" /> : `${p.symbol}${(item?.price * (p.rate || 1)).toFixed(2)} ${p.currency}`}</span>
            </Button>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
};
