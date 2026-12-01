import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api } from "@/lib/api";
import { NotesBody, notesTitle } from "@/components/WhatsNew";

export const ReleaseNotesArchive = () => {
  const [open, setOpen] = useState(false);
  const { data = [], isLoading } = useQuery({ queryKey: ["ww-release-notes"], enabled: open,
    queryFn: () => api.get("/ww/release-notes").then((r) => r.data) });
  return (
    <>
      <button onClick={() => setOpen(true)} className="text-xs font-mono text-ash underline underline-offset-4 decoration-gold/40 hover:text-gold transition-colors"
        data-testid="release-notes-link">Release notes</button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="bg-tome border-gold/30 max-w-2xl max-h-[80vh] overflow-y-auto" data-testid="release-notes-dialog">
          <DialogHeader>
            <DialogTitle className="font-heading text-parchment">Release notes</DialogTitle>
            <DialogDescription className="text-ash">Official WorldWard notes for each edition this app has run.</DialogDescription>
          </DialogHeader>
          {isLoading && <p className="tactical-label">Loading…</p>}
          {!isLoading && !data.length && <p className="text-sm text-dust" data-testid="release-notes-empty">No release notes yet.</p>}
          <div className="space-y-8">
            {data.map((n) => (
              <section key={n.version} className="border-t border-line pt-5" data-testid={`release-notes-${n.version}`}>
                <p className="tactical-label mb-1">WorldWard {n.version}</p>
                <h3 className="font-heading text-base text-parchment mb-3">{notesTitle(n.notes, n.version)}</h3>
                <NotesBody md={n.notes} testid={`release-notes-body-${n.version}`} />
              </section>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
};
