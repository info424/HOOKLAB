"use client";
// Beach Please Wrapped, step 1: nickname + the shows the fan attended. Text only, no artist photos.
import { useState } from "react";
import type { FestivalSet, Lineup } from "@/lib/types";

const DAYS = ["Vineri", "Sâmbătă", "Duminică"] as const;
const MIN_SETS = 3;
const MAX_SETS = 12;

// "00:30" belongs to the same festival night as "23:30", so early-morning times sort after the evening.
const nightMinutes = (t: string) => {
  const [h, m] = t.split(":").map(Number);
  return (h < 12 ? h + 24 : h) * 60 + (m || 0);
};

export function nicknameError(n: string): string | null {
  const t = n.trim();
  if (t.length < 2 || t.length > 20) return "Nickname-ul are între 2 și 20 de caractere.";
  if (t.includes("@")) return "Fără email: doar un nickname.";
  return null;
}

export default function SetPicker({ lineup, error, onGo }: {
  lineup: Lineup | null;
  error: string | null;               // backend BAD_INPUT message (Romanian), or a load error
  onGo: (nickname: string, setIds: string[]) => void;
}) {
  const [nickname, setNickname] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [day, setDay] = useState<string>(DAYS[0]);
  const [touched, setTouched] = useState(false);

  const nickErr = nicknameError(nickname);
  const sets: FestivalSet[] = (lineup?.sets ?? [])
    .filter((s) => s.day === day)
    .sort((a, b) => nightMinutes(a.start) - nightMinutes(b.start));
  const toggle = (id: string) =>
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= MAX_SETS ? p : [...p, id]));
  const canGo = picked.length >= MIN_SETS && !nickErr;

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setTouched(true);
    if (canGo) onGo(nickname.trim(), picked);
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-5 px-5 pb-8 pt-8">
      <header>
        <h1 className="font-display text-[40px] font-bold leading-[1.05]">Beach, Please! Wrapped</h1>
        <p className="mt-2 text-[18px] text-mute">
          Alege concertele la care ai fost. Primești povestea ta și un clip de 15 s, gata de postat.
        </p>
        {lineup && (
          <p className="mt-3 inline-block rounded-lg border border-line px-3 py-1 text-[18px] text-mute">
            {lineup.festival} · {lineup.edition}
          </p>
        )}
      </header>

      <label className="flex flex-col gap-2">
        <span className="text-[20px] font-semibold">Nickname</span>
        <input
          value={nickname}
          onChange={(e) => setNickname(e.target.value)}
          onBlur={() => setTouched(true)}
          maxLength={20}
          autoComplete="off"
          placeholder="nickname, nu numele tău real"
          aria-invalid={touched && !!nickErr}
          className="rounded-xl border border-line bg-panel px-4 py-3 text-[20px] text-white placeholder:text-[#8a8a8a]"
        />
        {touched && nickErr && <span className="text-[18px] text-[#ff8a7a]">{nickErr}</span>}
      </label>

      <div role="tablist" aria-label="Ziua" className="grid grid-cols-3 gap-2">
        {DAYS.map((d) => {
          const n = (lineup?.sets ?? []).filter((s) => s.day === d && picked.includes(s.set_id)).length;
          return (
            <button key={d} type="button" role="tab" aria-selected={day === d} onClick={() => setDay(d)}
              className={`rounded-xl px-2 py-3 text-[18px] font-semibold ${
                day === d ? "bg-white text-black" : "bg-panel text-white hover:bg-line"}`}>
              {d}{n > 0 && <span className="ml-1 opacity-70">({n})</span>}
            </button>
          );
        })}
      </div>

      {!lineup && !error && <p className="text-[18px] text-mute">Încărcăm programul…</p>}

      <ul className="flex flex-col gap-3">
        {sets.map((s) => {
          const on = picked.includes(s.set_id);
          return (
            <li key={s.set_id}>
              <button type="button" aria-pressed={on} onClick={() => toggle(s.set_id)}
                className={`relative w-full rounded-2xl border-2 px-4 py-4 pr-14 text-left transition-colors ${
                  on ? "border-hi bg-[#1f1d08]" : "border-line bg-panel hover:border-[#555]"}`}>
                <span className="block font-display text-[28px] font-bold leading-tight break-words">{s.artist}</span>
                <span className="mt-1 block text-[18px] text-mute">{s.stage} · {s.start}–{s.end}</span>
                <span aria-hidden
                  className={`absolute right-4 top-4 grid size-8 place-items-center rounded-full border-2 text-[18px] font-bold ${
                    on ? "border-hi bg-hi text-black" : "border-[#555] text-transparent"}`}>
                  ✓
                </span>
              </button>
            </li>
          );
        })}
      </ul>

      <div className="sticky bottom-0 -mx-5 flex flex-col gap-2 bg-ink/95 px-5 pb-4 pt-3 backdrop-blur">
        <p className="text-[18px] text-mute" aria-live="polite">
          <span className="font-bold text-white">{picked.length} alese</span>
          {picked.length < MIN_SETS ? ` · mai alege ${MIN_SETS - picked.length}` : ` · maximum ${MAX_SETS}`}
        </p>
        <button type="submit" disabled={!canGo}
          className="rounded-2xl bg-hi px-6 py-4 text-[22px] font-bold text-black hover:brightness-110
            disabled:cursor-not-allowed disabled:bg-line disabled:text-mute">
          Fă-mi Wrapped-ul
        </button>
        {error && <p role="alert" className="text-[18px] text-[#ff8a7a]">{error}</p>}
      </div>
    </form>
  );
}
