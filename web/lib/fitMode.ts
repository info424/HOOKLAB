// v2 H: "Ecran complet" state lives on <html class="fit"> plus localStorage, read through useSyncExternalStore.
const KEY = "hooklab-fit";
const EVENT = "hooklab-fit";

export const fitMode = {
  get: () => document.documentElement.classList.contains("fit"),
  set(on: boolean) {
    document.documentElement.classList.toggle("fit", on);
    try { localStorage.setItem(KEY, on ? "1" : "0"); } catch { /* private mode */ }
    window.dispatchEvent(new Event(EVENT));
  },
  subscribe(cb: () => void) {
    window.addEventListener(EVENT, cb);
    return () => window.removeEventListener(EVENT, cb);
  },
};

// Runs in <head> before first paint (layout.tsx), so a saved "Ecran complet" never flashes the normal layout.
export const fitBootScript =
  `try{if(localStorage.getItem("${KEY}")==="1")document.documentElement.classList.add("fit")}catch(e){}`;
