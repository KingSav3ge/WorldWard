import { useEffect, useState } from "react";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";

const LABEL = { speak: "Speak", offer: "Offer", counteroffer: "Counteroffer", accept: "Accept", decline: "Decline", withdraw: "Withdraw" };

export const CommunicationPanel = ({ view, blocked, onPrepare }) => {
  const cc = view.communication_control;
  const targets = (cc?.channels || []).flatMap((ch) => ch.participants.map((p) => ({ ...p, channel_id: ch.channel_id })));
  const [to, setTo] = useState("");
  const [command, setCommand] = useState("speak");
  const [words, setWords] = useState("");
  const [terms, setTerms] = useState({ from: "", to: "", material: "grain", quantity: "1", authority_id: "" });
  const [counter, setCounter] = useState(null);
  useEffect(() => { setWords(""); setCounter(null); }, [view.revision]);
  if (!targets.length && !(cc?.offers || []).length) return null;
  const target = targets.find((t) => `${t.channel_id}|${t.actor_id}` === to) || targets[0];
  const cmds = [...(target?.supported_commands || []), ...(counter ? ["counteroffer"] : [])];
  const cmd = cmds.includes(command) ? command : cmds[0];
  const termsText = (t) => `${t.quantity} ${t.material} from ${t.from || "?"} to ${t.to || "?"}`;

  const send = () => {
    const details = ["offer", "counteroffer"].includes(cmd)
      ? { terms: { ...terms, quantity: Number(terms.quantity) }, ...(cmd === "counteroffer" ? { counter_to: counter } : {}) } : {};
    onPrepare({ command: cmd, recipient: target.actor_id, channel_id: target.channel_id, details, intention: words, termsText: details.terms ? termsText(terms) : null });
  };
  const answer = (o, c) => {
    if (c === "counteroffer") {
      setCounter(o.offer_id); setCommand("counteroffer");
      setTerms({ from: o.terms.to, to: o.terms.from, material: o.terms.material, quantity: String(o.terms.quantity), authority_id: "" });
      return;
    }
    const other = o.offerer === view.actor_id ? o.recipient : o.offerer;
    onPrepare({ command: c, recipient: other, channel_id: o.channel_id, details: { offer_id: o.offer_id, terms_digest: o.terms_digest }, intention: words, termsText: termsText(o.terms) });
  };

  return (
    <section className="space-y-4 border border-line p-5" data-testid="communication-panel">
      <p className="tactical-label">Speech & offers · your words are recorded as testimony</p>
      {(cc.offers || []).map((o) => (
        <div key={o.offer_id} className="border border-gold/30 p-3 text-sm" data-testid={`offer-${o.offer_id}`}>
          <p className="text-gold text-xs">Proposed (not yet accepted)</p>
          <p className="text-parchment">{termsText(o.terms)}</p>
          <div className="flex flex-wrap gap-2 mt-2">{(o.supported_commands || []).map((s) => (
            <Button key={s.command} size="sm" variant="outline" className="border-line" disabled={blocked || (s.command !== "counteroffer" && !words.trim())}
              onClick={() => answer(o, s.command)} data-testid={`offer-${s.command}-${o.offer_id}`}>{LABEL[s.command] || s.command}</Button>))}</div>
        </div>
      ))}
      {targets.length > 0 && (
        <div className="grid sm:grid-cols-2 gap-3">
          <select value={to} onChange={(e) => setTo(e.target.value)} className="h-10 bg-tome border border-line px-3 text-sm text-parchment" data-testid="communication-recipient-select">
            {targets.map((t) => <option key={`${t.channel_id}|${t.actor_id}`} value={`${t.channel_id}|${t.actor_id}`}>{t.actor_id} · {t.channel_id}</option>)}
          </select>
          <select value={cmd} onChange={(e) => setCommand(e.target.value)} className="h-10 bg-tome border border-line px-3 text-sm text-parchment" data-testid="communication-command-select">
            {cmds.map((c) => <option key={c} value={c}>{LABEL[c] || c}</option>)}
          </select>
        </div>
      )}
      {["offer", "counteroffer"].includes(cmd) && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2" data-testid="communication-terms">
          {["from", "to", "material", "quantity", "authority_id"].map((k) => (
            <Input key={k} value={terms[k]} onChange={(e) => setTerms({ ...terms, [k]: e.target.value })} placeholder={k.replace("_", " ")} className="bg-tome border-line h-9 text-sm" data-testid={`communication-term-${k}`} />))}
        </div>
      )}
      <Textarea value={words} onChange={(e) => setWords(e.target.value)} rows={2} placeholder="Your exact words…" className="bg-tome border-line font-prose" data-testid="communication-words" />
      {targets.length > 0 && <Button disabled={blocked || !words.trim()} onClick={send} variant="outline" className="border-gold/40 text-gold" data-testid="communication-review-button">Review {LABEL[cmd] || cmd}</Button>}
    </section>
  );
};
