"use client";
// v2: full-screen "how it learns" view for the pitch. Shows the loop generate -> post -> measure -> learn ->
// next batch, and marks what already runs in HOOKLAB (solid) versus what is a concept after the demo (dashed).
import { Fragment, useEffect, useRef } from "react";

type Item = { text: string; real: boolean };
type Step = { title: string; line: string; items: Item[] };

const STEPS: Step[] = [
  {
    title: "Generează",
    line: "3 hook-uri × 3 stiluri = 9 clipuri",
    items: [
      { text: "Clipuri din hook-urile piesei", real: true },
      { text: "Segmente din video-ul tău", real: true },
      { text: "Scor explicabil pe 4 părți", real: true },
    ],
  },
  {
    title: "Postează top 3",
    line: "Cele mai bune 3 variante ies primele",
    items: [
      { text: "Descarci clipul, copiezi textul", real: true },
      { text: "Editezi textul, scorul se recalculează", real: true },
      { text: "Postare automată pe platforme", real: false },
    ],
  },
  {
    title: "Verifică după 48\u00a0h",
    line: "Rezultate reale, după un timp fix",
    items: [
      { text: "Cifrele intră în șablonul CSV", real: true },
      { text: "Date preluate direct din API-ul platformelor", real: false },
    ],
  },
  {
    title: "Învață",
    line: "Măsoară → învață, prin CSV",
    items: [
      { text: "Încarci CSV-ul, modelul se adaptează", real: true },
      { text: "Un model pentru fiecare cont", real: false },
      { text: "Învățare comună între conturi și piese", real: false },
    ],
  },
  {
    title: "Următorul lot",
    line: "Scorurile se recalculează cu modelul nou",
    items: [
      { text: "Recalculare scoruri, fără re-randare", real: true },
    ],
  },
];

const box = (real: boolean) =>
  `rounded-xl border-[3px] px-3 py-2 text-lg leading-snug ${real ? "border-white border-solid" : "border-mute border-dashed text-mute"}`;

export default function FeedbackLoop({ onClose }: { onClose: () => void }) {
  const closeBtn = useRef<HTMLButtonElement>(null);
  const close = useRef(onClose);
  useEffect(() => { close.current = onClose; });

  // Capture phase on window runs before the page's own shortcuts: Escape or L closes the view,
  // and the other single-key shortcuts (D, G, N, 1-3) are blocked while the overlay is open.
  useEffect(() => {
    closeBtn.current?.focus();
    const h = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "Escape" || e.key === "l" || e.key === "L") { e.preventDefault(); close.current(); }
      if (e.key.length === 1 || e.key === "Escape") e.stopPropagation();
    };
    window.addEventListener("keydown", h, true);
    return () => window.removeEventListener("keydown", h, true);
  }, []);

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="loop-title"
      className="fx-fade fixed inset-0 z-50 overflow-y-auto bg-ink px-4 py-6 sm:px-10 sm:py-8">
      <div className="mx-auto flex min-h-full max-w-[min(100%,120rem)] flex-col">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="loop-title" className="font-display text-[clamp(2rem,4vw,4rem)] font-bold leading-tight">
              Cum învață HOOK<span className="text-hi">LAB</span>
            </h2>
            <p className="mt-1 text-[clamp(1.15rem,1.6vw,1.7rem)] text-mute">
              De la câștigătorul ales după scor la câștigătorul măsurat.
            </p>
          </div>
          <button ref={closeBtn} onClick={onClose}
            className="whitespace-nowrap rounded-xl bg-line px-4 py-2 text-lg hover:bg-[#3a3a3a]">
            Închide <kbd>Esc</kbd>
          </button>
        </div>

        {/* Legend */}
        <ul className="mt-6 flex flex-wrap items-center gap-x-8 gap-y-3 text-xl">
          <li className="flex items-center gap-3">
            <span aria-hidden className="inline-block h-8 w-12 rounded-lg border-[3px] border-solid border-white" />
            Deja în HOOKLAB
          </li>
          <li className="flex items-center gap-3">
            <span aria-hidden className="inline-block h-8 w-12 rounded-lg border-[3px] border-dashed border-mute" />
            Concept, planificat după demo
          </li>
          <li className="flex items-center gap-3">
            <svg aria-hidden width="56" height="28" viewBox="0 0 56 28" className="text-hi">
              <path d="M54 14 H16" stroke="currentColor" strokeWidth="4" fill="none" />
              <path d="M18 3 L2 14 L18 25 Z" fill="currentColor" />
            </svg>
            Înapoi cu ce am învățat
          </li>
        </ul>

        {/* The cycle: five steps left to right, then one arrow back to the start */}
        <ol className="mt-6 grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)] lg:gap-1">
          {STEPS.map((s, i) => (
            <Fragment key={s.title}>
              {i > 0 && (
                <li aria-hidden className="flex items-center justify-center text-[2rem] leading-none text-mute">
                  <span className="lg:hidden">↓</span><span className="hidden lg:inline">→</span>
                </li>
              )}
              <li className="fx-step flex flex-col rounded-2xl bg-panel p-3 xl:p-4" style={{ animationDelay: `${i * 110}ms` }}>
                <div className="flex items-center gap-3">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-hi font-display text-2xl font-bold text-black">
                    {i + 1}
                  </span>
                  <h3 className="font-display text-[clamp(1.4rem,1.9vw,2rem)] font-bold leading-tight">{s.title}</h3>
                </div>
                <p className="mt-2 text-xl leading-snug">{s.line}</p>
                <ul className="mt-3 flex flex-col gap-2">
                  {s.items.map((it) => (
                    <li key={it.text} className={box(it.real)}>
                      <span className="sr-only">{it.real ? "Deja în HOOKLAB: " : "Concept: "}</span>
                      {it.text}
                    </li>
                  ))}
                </ul>
              </li>
            </Fragment>
          ))}
        </ol>

        {/* Return arrow: from the last step back to the first */}
        <div aria-hidden className="fx-return relative mx-[10%] mt-2 hidden h-14 rounded-b-3xl border-x-4 border-b-4 border-hi lg:block">
          <span className="absolute -left-[0.95rem] -top-4 h-0 w-0 border-x-[0.85rem] border-b-[1.2rem] border-x-transparent border-b-hi" />
          <span className="absolute left-1/2 top-full -translate-x-1/2 -translate-y-1/2 whitespace-nowrap bg-ink px-4 font-display text-[clamp(1.3rem,1.8vw,1.9rem)] font-bold text-hi">
            Înapoi cu ce am învățat
          </span>
        </div>
        <p className="mt-4 text-center font-display text-[clamp(1.3rem,1.8vw,1.9rem)] font-bold text-hi lg:hidden">
          ↺ Înapoi cu ce am învățat
        </p>

        <p className="mt-auto pt-10 text-xl leading-snug text-mute">
          Scorul este o euristică explicabilă, nu o predicție de vizualizări. Ponderile sunt alese de noi
          și se ajustează doar din datele încărcate. Datele din fișierul exemplu sunt inventate.
        </p>
      </div>
    </div>
  );
}
