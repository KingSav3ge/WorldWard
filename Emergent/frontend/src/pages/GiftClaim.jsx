import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Gift } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";

export default function GiftClaim() {
  const { code } = useParams();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const { data: g, error, refetch } = useQuery({ queryKey: ["gift", code], queryFn: () => api.get(`/gifts/${code}`).then((r) => r.data), retry: false });
  const claim = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/gifts/${code}/claim`);
      toast.success(`${data.title} is now yours`);
      ["store", "entitlements"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      refetch();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  if (error) return <p className="p-16 text-center text-crimson" data-testid="gift-invalid">{errMsg(error)}</p>;
  if (!g) return <p className="p-16 text-center tactical-label">Opening your gift…</p>;
  return (
    <div className="mx-auto max-w-xl px-6 py-20 text-center space-y-5" data-testid="gift-claim-page">
      <Gift size={44} className="mx-auto text-gold" />
      <p className="tactical-label">A gift from {g.from}</p>
      <h1 className="font-heading text-4xl text-parchment" data-testid="gift-title">{g.title}{g.months ? ` · ${g.months} month${g.months > 1 ? "s" : ""}` : ""}</h1>
      {g.recipient_name && <p className="text-ash">For {g.recipient_name}</p>}
      {g.message && <blockquote className="font-prose text-xl text-ash italic border-l-2 border-gold pl-4 text-left">{g.message}</blockquote>}
      {g.status === "unclaimed" && !g.own && <Button disabled={busy} onClick={claim} className="h-12 px-8 font-heading tracking-widest" data-testid="gift-claim-button">{busy ? "Claiming…" : "Claim this gift"}</Button>}
      {g.own && g.status === "unclaimed" && <p className="text-sm text-dust" data-testid="gift-own-note">This is your gift link. Send it to your friend to claim on their account.</p>}
      {g.status !== "unclaimed" && <p className="text-sm text-dust" data-testid="gift-status">This gift is {g.status}.</p>}
      <Link to="/store" className="block text-sm text-gold">Go to the Store</Link>
    </div>
  );
}
