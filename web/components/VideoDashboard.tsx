"use client";
// v2 G: full-screen per-video dashboard for the pitch (key P). A CONCEPT view: every number here is
// made-up example data, labelled as such on screen. Real numbers would come from the platforms' APIs
// after the demo. No API calls, nothing from the contract.
import { useEffect, useMemo, useRef, useState } from "react";
import { STYLE_NAME } from "@/lib/labels";

type Region = { id: string; name: string; like: number; ret: number; age: number[] };
type Video = {
  id: string; scoreRank: number; realRank: number; score: number; views: number; likeBase: number;
  hook: string; style: string; tags: string[]; shares: number[]; age: number[]; ret: number[];
};

const AGES = ["13–17 ani", "18–24 ani", "25–34 ani", "35–44 ani", "45+ ani"];

// `like` and `ret` scale the video's base like rate and retention; `age` shifts its age mix (points).
const REGIONS: Region[] = [
  { id: "ro", name: "România", like: 1.0, ret: 1.0, age: [0, 0, 0, 0, 0] },
  { id: "md", name: "Rep. Moldova", like: 1.1, ret: 1.03, age: [2, 2, -2, -1, -1] },
  { id: "it", name: "Italia", like: 0.9, ret: 0.95, age: [-4, -6, 5, 3, 2] },
  { id: "es", name: "Spania", like: 0.95, ret: 0.96, age: [-4, -5, 4, 3, 2] },
  { id: "de", name: "Germania", like: 0.85, ret: 0.92, age: [-5, -7, 5, 4, 3] },
  { id: "other", name: "Alte țări", like: 0.9, ret: 0.97, age: [-2, -3, 2, 2, 1] },
];
const FILTERS = [{ id: "all", name: "Toate regiunile" }, ...REGIONS.slice(0, 5)];

// `shares` = % of views per region (same order as REGIONS); `ret` = % still watching at each second 0..12.
const VIDEOS: Video[] = [
  { id: "h1-pov", scoreRank: 3, realRank: 1, score: 94, views: 96400, likeBase: 0.144, hook: "Refren", style: "pov",
    tags: ["pov", "refren", "fyp", "noaptea"], shares: [52, 13, 12, 10, 8, 5], age: [19, 46, 23, 8, 4],
    ret: [100, 93, 87, 82, 78, 74, 79, 88, 80, 72, 66, 61, 57] },
  { id: "h1-punch", scoreRank: 1, realRank: 2, score: 98, views: 48200, likeBase: 0.11, hook: "Refren", style: "punch",
    tags: ["muzicaromaneasca", "refren", "fyp"], shares: [58, 14, 10, 8, 6, 4], age: [14, 41, 28, 11, 6],
    ret: [100, 88, 79, 72, 66, 61, 58, 71, 64, 55, 49, 44, 40] },
  { id: "h2-lyric", scoreRank: 2, realRank: 3, score: 96, views: 21900, likeBase: 0.08, hook: "Drop", style: "lyric",
    tags: ["drop", "versuri", "muzicanoua"], shares: [64, 12, 8, 7, 5, 4], age: [9, 33, 34, 16, 8],
    ret: [100, 84, 72, 63, 57, 52, 48, 45, 42, 47, 41, 36, 32] },
];

const fmt = (n: number) => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
const sec = (i: number) => `0:${String(i).padStart(2, "0")}`;
const sum = (xs: number[]) => xs.reduce((s, x) => s + x, 0);

// Chart geometry, in viewBox units.
const W = 640, H = 256, L = 56, R = 624, T = 18, B = 220;
const X = (i: number) => L + (i * (R - L)) / 12;
const Y = (v: number) => B - (v / 100) * (B - T);

function compute(v: Video, regionId: string) {
  const per = REGIONS.map((r, i) => {
    const views = Math.round((v.views * v.shares[i]) / 100);
    const raw = v.age.map((a, k) => Math.max(1, a + r.age[k]));
    const total = sum(raw);
    return {
      r, views, share: v.shares[i],
      likes: Math.round(views * v.likeBase * r.like),
      age: raw.map((x) => (x / total) * 100),
      ret: v.ret.map((x, k) => (k === 0 ? 100 : Math.min(100, x * r.ret))),
    };
  });
  const one = per.find((p) => p.r.id === regionId);
  const views = one ? one.views : sum(per.map((p) => p.views));
  const likes = one ? one.likes : sum(per.map((p) => p.likes));
  // "All regions" = average of the regions, weighted by their views.
  const mix = (pick: (p: (typeof per)[number]) => number[], n: number) =>
    Array.from({ length: n }, (_, k) => sum(per.map((p) => pick(p)[k] * p.views)) / views);
  const age = one ? one.age : mix((p) => p.age, AGES.length);
  const ret = one ? one.ret : mix((p) => p.ret, v.ret.length);

  // Retention spike: the biggest second-to-second rise, followed up to its local peak.
  let peak = 1;
  for (let i = 2; i < ret.length; i++) if (ret[i] - ret[i - 1] > ret[peak] - ret[peak - 1]) peak = i;
  let from = peak - 1;
  while (from > 0 && ret[from] > ret[from - 1]) from--;
  while (peak < ret.length - 1 && ret[peak + 1] > ret[peak]) peak++;

  const top = per.reduce((a, b) => (b.share > a.share ? b : a));
  return { per, views, likes, age, ret, peak, from, top, scope: one ? one.r.name : "toate regiunile" };
}

const card = "rounded-2xl bg-panel p-4 xl:p-5";
const cardTitle = "font-display text-[clamp(1.4rem,1.9vw,2rem)] font-bold leading-tight";
const tileValue = "font-display text-[clamp(2rem,3.2vw,3.4rem)] font-bold leading-tight";

function Bars({ rows }: { rows: { name: string; pct: number; of: number; hi: boolean; tip: string }[] }) {
  return (
    <ul className="mt-3 flex flex-col gap-2.5">
      {rows.map((r) => (
        <li key={r.name} title={r.tip} className="flex items-center gap-3 text-lg">
          <span className={`w-36 shrink-0 ${r.hi ? "font-bold" : ""}`}>{r.name}</span>
          <span className="h-5 min-w-0 flex-1">
            <span className="fx-grow block h-5 rounded-r" style={{ width: `${(r.pct / r.of) * 100}%`, background: r.hi ? "#56ff50" : "#338ced" }} />
          </span>
          <span className="w-14 shrink-0 text-right font-bold tabular-nums">{Math.round(r.pct)}%</span>
        </li>
      ))}
    </ul>
  );
}

export default function VideoDashboard({ onClose }: { onClose: () => void }) {
  const closeBtn = useRef<HTMLButtonElement>(null);
  const close = useRef(onClose);
  useEffect(() => { close.current = onClose; });
  const [videoId, setVideoId] = useState(VIDEOS[0].id);
  const [regionId, setRegionId] = useState("all");
  const [hover, setHover] = useState<number | null>(null);

  // Same pattern as FeedbackLoop: Escape or P closes, other single-key shortcuts are blocked while open.
  useEffect(() => {
    closeBtn.current?.focus();
    const h = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "Escape" || e.key === "p" || e.key === "P") { e.preventDefault(); close.current(); }
      if (e.key.length === 1 || e.key === "Escape") e.stopPropagation();
    };
    window.addEventListener("keydown", h, true);
    return () => window.removeEventListener("keydown", h, true);
  }, []);

  const v = VIDEOS.find((x) => x.id === videoId) ?? VIDEOS[0];
  const d = useMemo(() => compute(v, regionId), [v, regionId]);
  const line = "M" + d.ret.map((val, i) => `${X(i).toFixed(1)},${Y(val).toFixed(1)}`).join(" L");
  const gain = Math.round(d.ret[d.peak] - d.ret[d.from]);
  const moved = v.scoreRank - v.realRank;
  const maxAge = Math.max(...d.age);
  const topAge = d.age.indexOf(maxAge);
  const pick = (id: string, set: (id: string) => void) => () => { set(id); setHover(null); };

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="dash-title"
      className="fx-fade fixed inset-0 z-50 overflow-y-auto bg-ink px-4 py-6 sm:px-10 sm:py-8">
      <div className="mx-auto flex max-w-[min(100%,120rem)] flex-col gap-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 id="dash-title" className="font-display text-[clamp(2rem,4vw,4rem)] font-bold leading-tight">
              Panou per <span className="text-hi">video</span>
            </h2>
            <p className="mt-1 text-[clamp(1.15rem,1.6vw,1.7rem)] text-mute">
              Cum s-a descurcat fiecare clip postat, față de locul dat de scor.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <span className="whitespace-nowrap rounded-full border-2 border-hi px-4 py-1.5 text-lg font-bold text-hi">
              Concept · date inventate
            </span>
            <button ref={closeBtn} onClick={onClose}
              className="whitespace-nowrap rounded-xl bg-line px-4 py-2 text-lg hover:bg-[#3a3a3a]">
              Închide <kbd>Esc</kbd>
            </button>
          </div>
        </div>

        {/* Which posted clip */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {VIDEOS.map((x) => {
            const on = x.id === v.id;
            return (
              <button key={x.id} onClick={pick(x.id, setVideoId)} aria-pressed={on}
                className={`rounded-2xl border-[3px] px-4 py-3 text-left ${on ? "border-hi bg-hi text-black" : "border-line bg-panel hover:border-mute"}`}>
                <span className="block font-display text-2xl font-bold">{x.id}</span>
                <span className="block text-lg leading-snug">
                  Scor: locul {x.scoreRank} · Rezultate: locul {x.realRank} · {fmt(x.views)} vizualizări
                </span>
              </button>
            );
          })}
        </div>

        {/* Region filter: changes views, likes, retention and age */}
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="mr-1 text-lg font-bold uppercase tracking-wider text-mute">Regiune</span>
          {FILTERS.map((r) => {
            const on = r.id === regionId;
            return (
              <button key={r.id} onClick={pick(r.id, setRegionId)} aria-pressed={on}
                className={`rounded-full border-2 px-4 py-1.5 text-lg font-bold ${on ? "border-white bg-white text-black" : "border-line hover:border-mute"}`}>
                {r.name}
              </button>
            );
          })}
        </div>

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className={card}>
            <p className="text-lg text-mute">Vizualizări</p>
            <p className={tileValue}>{fmt(d.views)}</p>
            <p className="text-lg text-mute">{d.scope}</p>
          </div>
          <div className={card}>
            <p className="text-lg text-mute">Aprecieri</p>
            <p className={tileValue}>{fmt(d.likes)}</p>
            <p className="text-lg text-mute">{((d.likes / d.views) * 100).toFixed(1).replace(".", ",")}% din vizualizări</p>
          </div>
          <div className={card}>
            <p className="text-lg text-mute">Vârf de retenție</p>
            <p className={tileValue}>{sec(d.peak)}</p>
            <p className="text-lg text-mute">+{gain} puncte față de {sec(d.from)}</p>
          </div>
          <div className={card}>
            <p className="text-lg text-mute">Loc după scor → loc real</p>
            <p className={tileValue}>{v.scoreRank} → {v.realRank}</p>
            <p className="text-lg text-mute">
              {moved > 0 ? `A urcat ${moved} ${moved === 1 ? "loc" : "locuri"}` : moved < 0 ? `A coborât ${-moved} ${moved === -1 ? "loc" : "locuri"}` : "Același loc"}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
          <section className={`${card} lg:col-span-2`}>
            <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
              <h3 className={cardTitle}>Retenție în clip</h3>
              <p className="text-lg font-bold" aria-live="polite">
                {hover === null ? "Treci peste grafic pentru valori" : `${sec(hover)} · ${Math.round(d.ret[hover])}% încă se uită`}
              </p>
            </div>
            <p className="text-lg text-mute">Câți spectatori încă se uită, secundă cu secundă · {d.scope} · exemplu</p>
            <svg viewBox={`0 0 ${W} ${H}`} role="img" className="mt-2 block h-auto w-full" onMouseLeave={() => setHover(null)}
              aria-label={`Retenție pe secunde: de la 100% la ${Math.round(d.ret[d.ret.length - 1])}%, cu vârf la ${sec(d.peak)}.`}>
              {[100, 75, 50, 25, 0].map((g) => (
                <g key={g}>
                  <line x1={L} x2={R} y1={Y(g)} y2={Y(g)} stroke={g === 0 ? "#555" : "#2a2a2a"} strokeWidth="1" />
                  <text x={L - 8} y={Y(g) + 6} textAnchor="end" fontSize="17" fill="#a3a3a3">{g}%</text>
                </g>
              ))}
              {[0, 3, 6, 9, 12].map((i) => (
                <text key={i} x={X(i)} y={B + 28} textAnchor={i === 12 ? "end" : i === 0 ? "start" : "middle"} fontSize="17" fill="#a3a3a3">{sec(i)}</text>
              ))}
              <path d={`${line} L${R},${B} L${L},${B} Z`} fill="#338ced" fillOpacity="0.14" className="fx-area" key={`a-${videoId}-${regionId}`} />
              <path key={`l-${videoId}-${regionId}`} className="fx-trace" pathLength={1} d={line} fill="none" stroke="#338ced" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
              {hover !== null && (
                <>
                  <line x1={X(hover)} x2={X(hover)} y1={T} y2={B} stroke="#a3a3a3" strokeWidth="1" />
                  <circle cx={X(hover)} cy={Y(d.ret[hover])} r="5" fill="#338ced" stroke="#161616" strokeWidth="2" />
                </>
              )}
              <circle cx={X(d.peak)} cy={Y(d.ret[d.peak])} r="7" fill="#56ff50" stroke="#161616" strokeWidth="2" />
              <text x={X(d.peak)} y={Y(d.ret[d.peak]) - 14} textAnchor="middle" fontSize="17" fontWeight="700" fill="#fff">
                {sec(d.peak)} · {Math.round(d.ret[d.peak])}%
              </text>
              {d.ret.map((_, i) => (
                <rect key={i} x={X(i) - 24} y={T} width="48" height={B - T} fill="transparent"
                  onMouseEnter={() => setHover(i)} onClick={() => setHover(i)} />
              ))}
            </svg>
            <ul className="mt-1 flex flex-wrap gap-x-8 gap-y-1 text-lg text-mute">
              <li className="flex items-center gap-2.5"><span aria-hidden className="inline-block h-1 w-7 rounded bg-[#338ced]" />Spectatori rămași</li>
              <li className="flex items-center gap-2.5"><span aria-hidden className="inline-block h-4 w-4 rounded-full bg-hi" />Vârf: cea mai mare creștere</li>
            </ul>
          </section>

          <section className={card}>
            <h3 className={cardTitle}>Etichete folosite</h3>
            <p className="mt-3 text-lg text-mute">Hashtaguri din postare</p>
            <ul className="mt-2 flex flex-wrap gap-2">
              {v.tags.map((t) => (
                <li key={t} className="rounded-full border-2 border-line px-3 py-1 text-lg">#{t}</li>
              ))}
            </ul>
            <p className="mt-5 text-lg text-mute">Etichete HOOKLAB</p>
            <dl className="mt-2 text-lg">
              {[["Tip de hook", v.hook], ["Stil video", STYLE_NAME[v.style] ?? v.style], ["Scor", `${v.score} / 100`]].map(([k, val]) => (
                <div key={k} className="flex justify-between gap-4 border-b border-line py-2 last:border-b-0">
                  <dt className="text-mute">{k}</dt>
                  <dd className="font-bold">{val}</dd>
                </div>
              ))}
            </dl>
          </section>
        </div>

        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <section className={card}>
            <h3 className={cardTitle}>Unde a fost văzut</h3>
            <p className="mt-1 text-xl">Cei mai mulți spectatori: <strong>{d.top.r.name} · {d.top.share}%</strong></p>
            <p className="text-lg text-mute">Parte din vizualizări pe regiune · exemplu</p>
            <Bars key={`r-${videoId}-${regionId}`} rows={d.per.map((p) => ({
              name: p.r.name, pct: p.share, of: d.top.share,
              hi: regionId === "all" ? p === d.top : p.r.id === regionId,
              tip: `${p.r.name}: ${fmt(p.views)} vizualizări, ${fmt(p.likes)} aprecieri`,
            }))} />
          </section>
          <section className={card}>
            <h3 className={cardTitle}>Vârsta spectatorilor</h3>
            <p className="mt-1 text-xl">Grupa cea mai mare: <strong>{AGES[topAge]} · {Math.round(maxAge)}%</strong></p>
            <p className="text-lg text-mute">Parte din spectatori pe grupe de vârstă · {d.scope} · exemplu</p>
            <Bars key={`g-${videoId}-${regionId}`} rows={d.age.map((a, k) => ({
              name: AGES[k], pct: a, of: maxAge, hi: k === topAge,
              tip: `${AGES[k]}: aproximativ ${fmt((d.views * a) / 100)} spectatori`,
            }))} />
          </section>
        </div>

        <p className="pt-2 text-xl leading-snug text-mute">
          Toate cifrele de pe această pagină sunt inventate, ca exemplu. Retenția pe secunde, regiunile și vârsta
          ar veni din API-urile platformelor, după demo. Scorul rămâne o euristică explicabilă, nu o predicție de vizualizări.
        </p>
      </div>
    </div>
  );
}
