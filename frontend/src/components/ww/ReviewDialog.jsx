import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";

export const ReviewDialog = ({ review, busy, onConfirm, onWithdraw, onEdit }) => (
  <Dialog open={!!review} onOpenChange={(o) => { if (!o && !busy) onWithdraw(); }}>
    <DialogContent className="bg-tome border-line max-w-lg" data-testid="action-review-dialog">
      {review && (
        <>
          <DialogHeader>
            <p className="tactical-label">Review your attempt · nothing is committed yet</p>
            <DialogTitle className="font-heading text-2xl text-parchment" data-testid="action-review-title">{review.title}</DialogTitle>
            <DialogDescription className="text-ash">{review.description}</DialogDescription>
          </DialogHeader>
          <blockquote className="border-l-2 border-gold pl-4 font-prose text-lg text-parchment whitespace-pre-line" data-testid="action-review-words">{review.packet.intention}</blockquote>
          {review.terms && <p className="text-xs text-gold" data-testid="action-review-terms">Proposed (not yet accepted): {review.terms}</p>}
          <p className="text-xs text-dust">The engine checks current control, place, rules and resources when you confirm. If it rejects the attempt, nothing changes.</p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Button disabled={busy} onClick={onConfirm} className="font-heading tracking-widest" data-testid="action-review-confirm">{busy ? "Committing…" : "Confirm"}</Button>
            <Button disabled={busy} variant="outline" className="border-line" onClick={onEdit} data-testid="action-review-edit">Edit words</Button>
            <Button disabled={busy} variant="ghost" className="text-crimson" onClick={onWithdraw} data-testid="action-review-withdraw">Withdraw</Button>
          </div>
        </>
      )}
    </DialogContent>
  </Dialog>
);
