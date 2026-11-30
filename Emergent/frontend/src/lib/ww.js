export const newRid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`).replace(/[^A-Za-z0-9_-]/g, "");

export const readLocal = (k) => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };
export const writeLocal = (k, v) => (v == null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)));

export const elapsedLabel = (s) => {
  if (s == null) return "";
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return [h && `${h} h`, m && `${m} min`, r && `${r} s`].filter(Boolean).join(" ") || "0 s";
};

export const STATUS_LABEL = {
  completed_successfully: "Engine result",
  completed_unsuccessfully: "Engine result · not achieved",
  declared_not_resolved: "Recorded intent · unresolved",
  testimony: "Testimony",
  established: "Established",
};
