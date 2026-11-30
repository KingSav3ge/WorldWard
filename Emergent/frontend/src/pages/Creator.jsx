import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Banknote, ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";
import { CreatorStatements } from "@/components/CreatorStatements";

export default function Creator() {
  const { data, refetch } = useQuery({ queryKey: ["creator-me"], queryFn: () => api.get("/creators/me").then((r) => r.data) });
  const go = async (path, body) => {
    try { const { data: d } = await api.post(path, body); window.location.href = d.url; } catch (e) { toast.error(errMsg(e)); refetch(); }
  };
  const ready = data?.charges_enabled && data?.payouts_enabled;
  const [country, setCountry] = useState("ca");
  const COUNTRIES = [["ca", "Canada"], ["us", "United States"], ["gb", "United Kingdom"], ["au", "Australia"], ["ie", "Ireland"], ["de", "Germany"], ["fr", "France"], ["nl", "Netherlands"], ["nz", "New Zealand"]];
  return (
    <div className="mx-auto max-w-[900px] px-4 sm:px-8 py-12 space-y-10" data-testid="creator-page">
      <div className="max-w-3xl">
        <p className="tactical-label mb-3">Creators</p>
        <h1 className="font-heading text-4xl sm:text-5xl text-parchment">Get paid for your campaigns</h1>
        <p className="font-prose text-lg text-ash mt-4">Connect a Stripe account and you receive {Math.round((data?.share || 0.8) * 100)}% of every sale of the store items assigned to you, paid out by Stripe.</p>
      </div>
      {data && !data.available && <p className="text-sm text-crimson" data-testid="creator-unavailable">Creator payouts open once the studio connects its Stripe account.</p>}
      <section className="bg-tome gold-frame p-6 space-y-4" data-testid="creator-status">
        <p className="tactical-label">Your payout account</p>
        <p className="text-parchment" data-testid="creator-status-text">
          {!data?.connected ? "Not connected" : ready ? "Ready: payments and payouts are enabled" : data.details_submitted ? "Under review by Stripe" : "Onboarding not finished"}
        </p>
        <div className="flex flex-wrap gap-3">
          {!data?.connected && (
            <select value={country} onChange={(e) => setCountry(e.target.value)} className="h-10 bg-tome border border-line px-3 text-parchment" data-testid="creator-country-select">
              {COUNTRIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          )}
          {!ready && <Button disabled={!data?.available} onClick={() => go("/creators/onboard", { origin_url: window.location.origin, country })} data-testid="creator-onboard-button">
            <Banknote size={14} className="mr-2" /> {data?.connected ? "Continue Stripe onboarding" : "Connect with Stripe"}</Button>}
          {data?.details_submitted && <Button variant="outline" className="border-line" onClick={() => go("/creators/dashboard")} data-testid="creator-dashboard-button">
            Payout dashboard <ExternalLink size={12} className="ml-2" /></Button>}
        </div>
      </section>
      {data?.connected && (
        <section className="grid sm:grid-cols-3 gap-4" data-testid="creator-earnings">
          <div className="border border-line p-4"><p className="tactical-label">Assigned items</p><p className="text-parchment mt-1">{data.items.join(", ") || "None yet"}</p></div>
          <div className="border border-line p-4"><p className="tactical-label">Sales</p><p className="text-parchment mt-1 font-mono">{data.sales_count}</p></div>
          <div className="border border-line p-4"><p className="tactical-label">Your share (before tax/fees)</p><p className="text-gold mt-1 font-mono" data-testid="creator-earned">${data.earned.toFixed(2)}</p></div>
        </section>
      )}
      {data?.connected && <CreatorStatements />}
    </div>
  );
}
