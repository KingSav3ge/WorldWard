import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { api } from "@/lib/api";
import { GiftLink } from "@/components/GiftDialog";

export default function PaymentSuccess() {
  const [params] = useSearchParams();
  const qc = useQueryClient();
  const sid = params.get("session_id");
  const [state, setState] = useState({ status: "checking" });

  useEffect(() => {
    if (!sid) { setState({ status: "missing" }); return undefined; }
    let tries = 0, stop = false;
    const poll = async () => {
      try {
        const { data } = await api.get(`/payments/status/${sid}`);
        if (data.payment_status === "paid") {
          setState({ status: "paid", title: data.title, gift: data.gift_code });
          ["store", "entitlements", "orders"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
          return;
        }
        if (data.payment_status === "expired") { setState({ status: "expired" }); return; }
      } catch { /* retry */ }
      if (!stop && ++tries < 15) setTimeout(poll, 2000); else if (!stop) setState({ status: "timeout" });
    };
    poll();
    return () => { stop = true; };
  }, [sid, qc]);

  const view = {
    checking: [Loader2, "Confirming your payment with Stripe…", "This takes a few seconds.", "animate-spin text-gold"],
    paid: [CheckCircle2, `${state.title || "Your purchase"} is ready`, "A receipt is on its way to your email.", "text-emerald"],
    expired: [XCircle, "This checkout expired", "No charge was made. You can start again from the Store.", "text-crimson"],
    timeout: [Loader2, "Still waiting for Stripe", "If you were charged, your purchase appears shortly. Check Billing.", "text-gold"],
    missing: [XCircle, "No payment to confirm", "Start from the Store.", "text-crimson"],
  }[state.status];
  const [Icon, title, body, cls] = view;
  return (
    <div className="mx-auto max-w-xl px-6 py-24 text-center space-y-5" data-testid="payment-success-page">
      <Icon size={44} className={`mx-auto ${cls}`} />
      <h1 className="font-heading text-3xl text-parchment" data-testid="payment-status-title">{title}</h1>
      <p className="text-ash">{body}</p>
      {state.gift && <GiftLink code={state.gift} />}
      <div className="flex justify-center gap-6 text-sm">
        <Link to="/store" className="text-gold" data-testid="payment-back-store">Back to the Store</Link>
        <Link to="/billing" className="text-ash hover:text-gold" data-testid="payment-billing-link">Billing</Link>
      </div>
    </div>
  );
}
