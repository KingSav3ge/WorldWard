import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { toast } from "sonner";
import { Gift } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const length = (m) => (m ? ` · ${m} month${m > 1 ? "s" : ""}` : "");

export default function GiftClaim() {
  const { code } = useParams();
  const { user, loading } = useAuth();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const { data: g, error, refetch } = useQuery({ queryKey: ["gift-public", code], retry: false,
    queryFn: () => api.get(`/public/gifts/${code}`).then((r) => r.data) });
  const { data: mine } = useQuery({ queryKey: ["gift", code], enabled: !!user, retry: false,
    queryFn: () => api.get(`/gifts/${code}`).then((r) => r.data) });
  const own = !!mine?.own;

  const claim = async () => {
    if (!user) { navigate("/login", { state: { from: `/gift/${code}` } }); return; }
    setBusy(true);
    try {
      const { data } = await api.post(`/gifts/${code}/claim`);
      toast.success(`${data.title} is now yours`);
      ["store", "entitlements", "gift"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      refetch();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };

  if (error) return <p className="min-h-screen bg-void p-16 text-center text-crimson" data-testid="gift-invalid">{errMsg(error)}</p>;
  if (!g || loading) return <p className="min-h-screen bg-void p-16 text-center tactical-label">Opening your gift…</p>;
  return (
    <div className="min-h-screen bg-void grain relative overflow-hidden" data-testid="gift-claim-page">
      {g.image && <img src={g.image} alt="" className="absolute inset-0 h-full w-full object-cover opacity-20 blur-sm scale-105" />}
      <div className="absolute inset-0 bg-gradient-to-b from-void/40 via-void/80 to-void" />
      <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}
        className="relative z-10 mx-auto max-w-xl px-6 py-16 text-center space-y-6">
        {g.image && (
          <motion.img initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.15, duration: 0.6 }}
            src={g.image} alt={g.title} className="mx-auto w-full max-w-md aspect-[16/9] object-cover gold-frame shadow-2xl" data-testid="gift-cover" />
        )}
        <motion.div initial={{ rotate: -8, scale: 0.8 }} animate={{ rotate: 0, scale: 1 }} transition={{ delay: 0.2, type: "spring" }}>
          <Gift size={48} className="mx-auto text-gold" />
        </motion.div>
        <p className="tactical-label" data-testid="gift-from">A gift from {g.from}</p>
        <h1 className="font-heading text-4xl sm:text-5xl text-parchment" data-testid="gift-title">{g.title}{length(g.months)}</h1>
        {g.recipient_name && <p className="text-ash" data-testid="gift-recipient">For {g.recipient_name}</p>}
        {g.message && <blockquote className="font-prose text-xl text-ash italic border-l-2 border-gold pl-4 text-left" data-testid="gift-message">{g.message}</blockquote>}
        {g.description && <p className="text-sm text-dust bg-tome/70 gold-frame p-4 text-left" data-testid="gift-description">{g.description}</p>}
        {g.status === "unclaimed" && !own && (
          <div className="space-y-2">
            <Button disabled={busy} onClick={claim} className="h-12 px-8 font-heading tracking-widest" data-testid="gift-claim-button">
              {busy ? "Claiming…" : user ? "Claim this gift" : "Sign in to claim"}</Button>
            {!user && <p className="text-xs text-dust" data-testid="gift-signin-note">New to WorldWard? You can create a free account on the next screen.</p>}
          </div>
        )}
        {own && g.status === "unclaimed" && <p className="text-sm text-dust" data-testid="gift-own-note">This is your gift link. Send it to your friend to claim on their account.</p>}
        {g.status !== "unclaimed" && <p className="text-sm text-dust" data-testid="gift-status">This gift is {g.status}.</p>}
        {user && <Link to="/library" className="block text-sm text-gold" data-testid="gift-library-link">Go to the Library</Link>}
      </motion.div>
    </div>
  );
}
