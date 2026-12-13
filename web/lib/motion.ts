"use client";
// Motion shared by the whole screen. One rhythm: arrivals decelerate, exits accelerate and are
// shorter, and only transform, opacity and clip-path animate (plus one text blur and line drawing
// in globals.css). Animations are decoration: no state
// waits for one to finish, input is never blocked, and reduced motion skips them all.
// CSS-driven motion (keyframes and fx-* classes) lives in app/globals.css.
import { useLayoutEffect, useRef, type RefObject } from "react";

export const EXIT_MS = 150;                     // the hooks section's exit on Generate
export const ENTER_AFTER_EXIT = EXIT_MS + 40;   // the next part arrives once the old one has left
export const EASE_OUT = "cubic-bezier(0.22, 1, 0.36, 1)";  // arrive
export const EASE_IN = "cubic-bezier(0.4, 0, 1, 1)";       // leave

// Critically damped spring (no overshoot, so nothing slides past its slot), sampled for linear().
const SPRING = "linear(0, 0.05, 0.159, 0.287, 0.414, 0.528, 0.627, 0.708, 0.775, 0.827, 0.868, 0.9, " +
  "0.925, 0.944, 0.958, 0.969, 0.977, 0.983, 0.987, 0.991, 0.993, 0.995, 0.996, 0.997, 1)";
let spring: string | null = null;
export function springEase() {
  spring ??= typeof CSS !== "undefined" && CSS.supports("transition-timing-function", "linear(0, 1)")
    ? SPRING : "cubic-bezier(0.2, 0.9, 0.25, 1)";
  return spring;
}

export function calm() {
  return typeof window === "undefined" || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

type Pos = { x: number; y: number };

// The variant grid. `ids` names the grid's children in DOM order (cards, then placeholder slots
// named "#<slot>"). After every commit, before paint:
// - a child that moved inside the grid glides from where it was drawn to its new place (FLIP,
//   grid-relative, so the winner panel pushing the whole grid down is not "movement");
// - a new card is dealt into its slot from a deck above the middle of the grid, one after another
//   (video-shotcraft "deck-deal-flyin"). A new placeholder only fades in.
// `firstDelay` holds back the first batch until the hooks section's exit is done.
export function useGridMotion(grid: RefObject<HTMLElement | null>, ids: string[], firstDelay: number) {
  const last = useRef<{ w: number; at: Map<string, Pos> } | null>(null);
  const moving = useRef(new Map<string, { el: HTMLElement; anim: Animation }>());

  useLayoutEffect(() => {
    const box = grid.current;
    if (!box) return;
    const kids = Array.from(box.children) as HTMLElement[];
    const prev = last.current;

    // Where each gliding card is drawn right now, then stop it so its layout box can be measured.
    const drift = new Map<string, Pos>();
    moving.current.forEach(({ el, anim }, id) => {
      const m = new DOMMatrixReadOnly(getComputedStyle(el).transform);
      drift.set(id, { x: m.m41, y: m.m42 });
      anim.cancel();
    });
    moving.current.clear();

    const origin = box.getBoundingClientRect();
    const at = new Map<string, Pos>();
    kids.forEach((el, i) => {
      const r = el.getBoundingClientRect();
      if (ids[i]) at.set(ids[i], { x: r.left - origin.left, y: r.top - origin.top });
    });
    last.current = { w: box.clientWidth, at };
    if (calm()) return;

    const sameWidth = prev?.w === box.clientWidth;   // a resize reflows the grid: no glide for that
    let fresh = 0;
    kids.forEach((el, i) => {
      const id = ids[i], now = at.get(id);
      if (!id || !now) return;
      const before = prev?.at.get(id);
      if (before) {
        if (!sameWidth) return;
        const d = drift.get(id) ?? { x: 0, y: 0 };
        const dx = before.x + d.x - now.x, dy = before.y + d.y - now.y;
        const dist = Math.hypot(dx, dy);
        if (dist < 1) return;
        const anim = el.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }],
          { duration: Math.min(450, 280 + dist * 0.25), easing: springEase() });
        moving.current.set(id, { el, anim });
        anim.onfinish = () => { if (moving.current.get(id)?.anim === anim) moving.current.delete(id); };
        return;
      }
      const delay = (prev ? 0 : firstDelay) + fresh++ * 70;
      if (id.startsWith("#")) {
        el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 320, delay, easing: EASE_OUT, fill: "backwards" });
        return;
      }
      const dx = box.clientWidth / 2 - (now.x + el.offsetWidth / 2);
      const dy = -Math.min(now.y + el.offsetHeight * 0.35, window.innerHeight * 0.5);
      const anim = el.animate([
        { opacity: 0, transform: `translate(${dx}px, ${dy}px) rotate(${dx > 0 ? -7 : 7}deg) scale(1.08)` },
        { opacity: 1, offset: 0.25 },
        { opacity: 1, transform: "none" },
      ], { duration: 460, delay, easing: "cubic-bezier(0.3, 0, 0.25, 1.12)", fill: "backwards" });
      moving.current.set(id, { el, anim });
      anim.onfinish = () => { if (moving.current.get(id)?.anim === anim) moving.current.delete(id); };
    });
  });
}

// A bar that keeps its real width (style.width) but, when it grows, reveals the new part with
// clip-path instead of animating width. An unfinished reveal jumps to its end first.
export function useGrowReveal(bar: RefObject<HTMLElement | null>, value: number) {
  const shown = useRef(0);
  const anim = useRef<Animation | null>(null);
  useLayoutEffect(() => {
    const el = bar.current, was = shown.current;
    shown.current = value;
    if (!el || value <= was || calm()) return;
    anim.current?.cancel();
    anim.current = el.animate([
      { clipPath: `inset(0 ${(1 - was / value) * 100}% 0 0 round 999px)` },
      { clipPath: "inset(0 0 0 0 round 999px)" },
    ], { duration: 600, easing: EASE_OUT });
  }, [bar, value]);
}

// The winner panel's video rises out of the winning card in the grid and grows into its place
// (it starts under the card, which is painted on top, so it seems to lift off it). Both boxes are
// measured in the same layout, so scrolling and scroll anchoring can't skew it. If the card is not
// on show yet (results came in while the grid was still fading in) or too far away (phones, where
// the grid sits far below), the clip settles in place instead.
export function riseFromCard(video: HTMLElement, card: HTMLElement | null): Animation {
  const to = video.getBoundingClientRect(), from = card?.getBoundingClientRect();
  let shown = 1;
  for (let e: Element | null = card; e && shown > 0.5; e = e.parentElement) shown *= +getComputedStyle(e).opacity;
  if (!from || shown <= 0.5 || !to.width || !to.height || Math.abs(from.top - to.top) > window.innerHeight * 1.25) {
    return video.animate([{ opacity: 0, transform: "scale(0.94)" }, { opacity: 1, transform: "none" }],
      { duration: 380, easing: EASE_OUT });
  }
  // Centre to centre, so the default transform-origin (the centre) does the rest.
  const dx = from.left + from.width / 2 - (to.left + to.width / 2);
  const dy = from.top + from.height / 2 - (to.top + to.height / 2);
  return video.animate([
    { transform: `translate(${dx}px, ${dy}px) scale(${from.width / to.width}, ${from.height / to.height})` },
    { transform: "none" },
  ], { duration: 420, easing: springEase() });
}
