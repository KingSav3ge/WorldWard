import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Archive, Play, RotateCcw, Trash2, XCircle } from "lucide-react";
import { api, errMsg, fileUrl } from "@/lib/api";
import { LAST_PLAY_KEY } from "@/components/AppShell";

const Act = ({ onClick, icon: Icon, label, testid, danger }) => (
  <button onClick={onClick} data-testid={testid} title={label}
    className={`inline-flex items-center gap-1.5 text-xs transition-colors ${danger ? "text-crimson/80 hover:text-crimson" : "text-ash hover:text-gold"}`}>
    <Icon size={13} /> {label}
  </button>
);

const Row = ({ c, run }) => {
  const navigate = useNavigate();
  const open = () => { localStorage.setItem(LAST_PLAY_KEY, c.campaign_id); navigate(`/play/${c.campaign_id}`); };
  return (
    <li data-theme={c.theme} className="flex items-center gap-4 border border-line bg-tome/60 p-3 hover:border-gold/40 transition-colors" data-testid={`ww-campaign-${c.campaign_id}`}>
      {c.portrait_url ? <img src={fileUrl(c.portrait_url)} alt="" className="h-14 w-11 object-cover" /> :
        <img src={c.cover_image} alt="" className="h-14 w-11 object-cover opacity-70" />}
      <div className="min-w-0 flex-1">
        <p className="font-heading text-parchment truncate">{c.name}</p>
        <p className="text-xs text-dust truncate">{c.entry_title} · {c.character_name || "character pending"} · {c.turns} committed {c.turns === 1 ? "result" : "results"}</p>
      </div>
      <span className="tactical-label hidden sm:inline" data-testid={`ww-campaign-status-${c.campaign_id}`}>{c.status}</span>
      <div className="flex flex-wrap gap-3 justify-end">
        {c.status === "active" && <Act onClick={open} icon={Play} label="Continue" testid={`ww-continue-${c.campaign_id}`} />}
        {c.status === "active" && <Act onClick={() => run(c, "archive")} icon={Archive} label="Archive" testid={`ww-archive-${c.campaign_id}`} />}
        {c.status !== "active" && <Act onClick={() => run(c, "restore")} icon={RotateCcw} label="Restore" testid={`ww-restore-${c.campaign_id}`} />}
        {c.status !== "trashed" && <Act onClick={() => run(c, "trash")} icon={Trash2} label="Trash" testid={`ww-trash-${c.campaign_id}`} danger />}
        {c.status === "trashed" && <Act onClick={() => run(c, "forever")} icon={XCircle} label="Delete forever" testid={`ww-delete-${c.campaign_id}`} danger />}
      </div>
    </li>
  );
};

export const WWCampaignList = ({ filter = "all", empty }) => {
  const qc = useQueryClient();
  const { data = [] } = useQuery({ queryKey: ["ww-campaigns"], queryFn: () => api.get("/ww/campaigns").then((r) => r.data) });
  const run = async (c, op) => {
    if (op === "forever" && !window.confirm(`Delete "${c.name}" forever? This cannot be undone.`)) return;
    try {
      if (op === "forever") await api.delete(`/ww/campaigns/${c.campaign_id}`);
      else await api.post(`/ww/campaigns/${c.campaign_id}/${op}`);
      qc.invalidateQueries({ queryKey: ["ww-campaigns"] });
      toast.success({ archive: "Archived", restore: "Restored", trash: "Moved to Trash", forever: "Deleted forever" }[op]);
    } catch (e) { toast.error(errMsg(e)); }
  };
  const rows = data.filter((c) => filter === "all" || c.status === filter);
  if (!rows.length) return empty || null;
  return <ul className="space-y-2" data-testid={`ww-campaign-list-${filter}`}>{rows.map((c) => <Row key={c.campaign_id} c={c} run={run} />)}</ul>;
};
