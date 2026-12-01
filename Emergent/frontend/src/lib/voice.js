import { useState } from "react";

const KEY = "ww.voice";
const read = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };

// Whisper accepts ISO-639-1 codes; "" lets it detect the language itself.
export const VOICE_LANGUAGES = [
  ["", "Detect automatically"], ["en", "English"], ["es", "Español"], ["fr", "Français"], ["de", "Deutsch"],
  ["it", "Italiano"], ["pt", "Português"], ["nl", "Nederlands"], ["pl", "Polski"], ["ru", "Русский"],
  ["uk", "Українська"], ["tr", "Türkçe"], ["ar", "العربية"], ["hi", "हिन्दी"], ["ja", "日本語"],
  ["ko", "한국어"], ["zh", "中文"], ["sv", "Svenska"], ["da", "Dansk"], ["no", "Norsk"], ["fi", "Suomi"],
];

export const voicePref = (k) => read()[k];

export const useVoicePref = (k, initial) => {
  const [value, setValue] = useState(() => read()[k] ?? initial);
  const set = (v) => { localStorage.setItem(KEY, JSON.stringify({ ...read(), [k]: v })); setValue(v); };
  return [value, set];
};

let current = null;
// One voice at a time: a new reading stops the previous one.
export const playAudio = (base64) => {
  current?.pause();
  current = new Audio(`data:audio/mp3;base64,${base64}`);
  return current.play();
};
