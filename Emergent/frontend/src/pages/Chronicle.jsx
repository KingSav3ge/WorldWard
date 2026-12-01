import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { api, errMsg } from "@/lib/api";
import { STATUS_LABEL } from "@/lib/ww";
import { ShareDialog } from "@/components/ShareDialog";

// Some engine records (such as the civil date) arrive as JSON; show them as plain "key: value" lines.
const readable = (text) => {
  if (typeof text !== "string" || !text.trim().startsWith("{")) return text;
  try {
    const obj = JSON.parse(text);
    return Object.entries(obj).map(([k, v]) => `${k.replace(/_/g, " ")}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join("\n");
  } catch { return text; }
};

const AREAS = [["timeline", "Timeline"], ["personal", "Personal"], ["biographies", "People"], ["places", "Places"]];

export default function Chronicle() {
  const { pid: cid } = useParams();
  const [area, setArea] = useState("timeline");
  const [q, setQ] = useState("");
  const { data: meta } = useQuery({ queryKey: ["ww-campaign", cid], queryFn: () => api.get(`/ww/campaigns/${cid}`).then((r) => r.data) });
  const { data, error } = useQuery({ queryKey: ["ww-chronicle", cid, area, q],
    queryFn: () => api.get(`/ww/campaigns/${cid}/chronicle`, { params: { area, q: q || undefined, limit: 100 } }).then((r) => r.data) });

  return (
    <div data-theme={meta?.meta?.theme} className="themed min-h-screen" data-testid="chronicle-page">
      <div className="relative z-10 mx-auto max-w-[1000px] px-4 sm:px-8 py-12 space-y-8">
        <div>
          <p className="tactical-label mb-2">The Chronicle · engine-received records only</p>
          <h1 className="font-heading text-4xl sm:text-5xl text-parchment">{meta?.meta?.name || "Chronicle"}</h1>
          <div className="flex flex-wrap items-center gap-4">
            <Link to={`/play/${cid}`} className="text-sm text-gold" data-testid="chronicle-back-to-play">← Back to the story</Link>
            <ShareDialog pid={cid} title={meta?.meta?.name} triggerClassName="ml-auto h-9" />
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {AREAS.map(([id, l]) => (
            <button key={id} onClick={() => setArea(id)} data-testid={`chronicle-area-${id}`}
              className={`text-[11px] font-mono uppercase px-3 py-1 border ${area === id ? "border-gold text-gold" : "border-line text-dust"}`}>{l}</button>))}
          <div className="relative ml-auto w-full sm:w-64">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-dust" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search records" className="pl-9 bg-tome border-line" data-testid="chronicle-search-input" />
          </div>
        </div>
        {error && <p className="text-crimson text-sm">{errMsg(error)}</p>}
        <ol className="space-y-3" data-testid="chronicle-entries">
          {(data?.entries || []).map((e) => (
            <li key={e.id} className="border-l-2 border-line pl-4 py-1" data-testid={`chronicle-entry-${e.id}`}>
              <p className="tactical-label">{STATUS_LABEL[e.status] || e.status} · {e.title}</p>
              <p className="font-prose text-lg text-ash whitespace-pre-line">{readable(e.text)}</p>
            </li>
          ))}
          {data && !data.entries.length && <p className="text-sm text-dust" data-testid="chronicle-empty">No received records in this area.</p>}
        </ol>
        {data?.pagination && <p className="text-xs text-dust">{data.pagination.total} records</p>}
      </div>
    </div>
  );
}
