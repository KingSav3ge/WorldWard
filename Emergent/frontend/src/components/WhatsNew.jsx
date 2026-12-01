import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Sparkles, X } from "lucide-react";
import { api } from "@/lib/api";

const inline = (text) => text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
  if (part.startsWith("**")) return <strong key={i} className="text-parchment">{part.slice(2, -2)}</strong>;
  if (part.startsWith("`")) return <code key={i} className="font-mono text-gold/90 text-[0.9em]">{part.slice(1, -1)}</code>;
  return part;
});

// Official release notes: "- " starts a bullet, indented lines continue it, "# " is the title.
const parse = (md) => {
  const blocks = [];
  md.split("\n").forEach((line) => {
    if (line.startsWith("# ")) blocks.push({ kind: "title", text: line.slice(2) });
    else if (line.startsWith("- ")) blocks.push({ kind: "li", text: line.slice(2) });
    else if (!line.trim()) blocks.push({ kind: "gap" });
    else {
      const last = blocks[blocks.length - 1];
      if (last && last.kind !== "gap" && last.kind !== "title") last.text += ` ${line.trim()}`;
      else blocks.push({ kind: "p", text: line.trim() });
    }
  });
  return blocks.filter((b) => b.kind !== "gap");
};

export const notesTitle = (md, version) => parse(md).find((b) => b.kind === "title")?.text || `WorldWard ${version}`;

export const NotesBody = ({ md, testid }) => (
  <ul className="space-y-2 text-sm text-ash list-disc pl-5" data-testid={testid}>
    {parse(md).filter((b) => b.kind !== "title").map((b, i) => b.kind === "li"
      ? <li key={i}>{inline(b.text)}</li>
      : <li key={i} className="-ml-5 list-none">{inline(b.text)}</li>)}
  </ul>
);

export const WhatsNew = () => {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["ww-whats-new"], queryFn: () => api.get("/ww/whats-new").then((r) => r.data) });
  if (!data?.show || !data.notes) return null;
  const title = notesTitle(data.notes, data.version);
  const close = async () => {
    qc.setQueryData(["ww-whats-new"], { ...data, show: false });
    await api.post("/ww/whats-new/dismiss").catch(() => {});
  };
  return (
    <motion.aside initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
      className="relative max-w-3xl bg-tome gold-frame p-6 pr-12" data-testid="whats-new-note">
      <button onClick={close} className="absolute top-4 right-4 text-dust hover:text-gold transition-colors" aria-label="Close what's new" data-testid="whats-new-close-btn"><X size={18} /></button>
      <p className="tactical-label mb-2 flex items-center gap-2"><Sparkles size={14} className="text-gold" /> What's new in {data.version}</p>
      <h2 className="font-heading text-base md:text-lg text-parchment mb-3" data-testid="whats-new-title">{title}</h2>
      <NotesBody md={data.notes} testid="whats-new-body" />
      <p className="mt-4 text-[11px] text-dust">From the official WorldWard release notes.</p>
    </motion.aside>
  );
};
