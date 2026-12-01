import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Switch } from "@/components/ui/switch";
import { api, errMsg } from "@/lib/api";

const PREFS = [
  ["gift_reminders", "Gift reminders", "Weekly reminders while a gift you bought is unclaimed (up to 3)"],
  ["plan_ending", "Plan ending", "A reminder three days before a Narrator Plan that won't renew ends"],
  ["new_chapters", "New chapters", "An email when a storybook you follow gets a new chapter"],
];

export const EmailPrefs = () => {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["email-prefs"], queryFn: () => api.get("/account/email-prefs").then((r) => r.data) });
  const set = async (k, v) => {
    qc.setQueryData(["email-prefs"], { ...data, [k]: v });
    try {
      const { data: d } = await api.put("/account/email-prefs", { [k]: v });
      qc.setQueryData(["email-prefs"], d);
      toast.success(v ? "Emails turned on" : "Emails turned off");
    } catch (e) { toast.error(errMsg(e)); qc.invalidateQueries({ queryKey: ["email-prefs"] }); }
  };
  return (
    <section className="space-y-3" data-testid="billing-email-prefs">
      <h2 className="font-heading text-base md:text-lg text-parchment">Email preferences</h2>
      <ul className="space-y-3">
        {PREFS.map(([k, label, hint]) => (
          <li key={k} className="flex items-center gap-4 border-b border-line pb-3">
            <div className="flex-1"><p className="text-parchment text-sm">{label}</p><p className="text-xs text-dust">{hint}</p></div>
            <Switch checked={data ? data[k] : true} disabled={!data} onCheckedChange={(v) => set(k, v)} data-testid={`email-pref-${k}`} />
          </li>
        ))}
      </ul>
      <p className="text-[11px] text-dust">Receipts, refund receipts and gift-claimed notices are always sent.</p>
    </section>
  );
};
