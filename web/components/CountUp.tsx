"use client";
// Rolls the first number in `text` up from 0 (adapted from video-shotcraft "gauge-readout-moves").
// It edits the text node React already owns, so later re-renders still update it.
import { useLayoutEffect, useRef } from "react";
import { calm } from "@/lib/motion";

export default function CountUp({ text, delay = 0 }: { text: string; delay?: number }) {
  const ref = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const node = ref.current?.firstChild;
    const found = text.match(/\d+/);
    if (!node || !found || calm()) return;
    const target = Number(found[0]);
    const show = (n: number) => { node.nodeValue = text.replace(found[0], String(n)); };
    let frame = 0;
    const start = performance.now() + delay;
    const step = (now: number) => {
      const p = Math.min(1, Math.max(0, (now - start) / 700));
      show(Math.round(target * (1 - (1 - p) ** 3)));
      if (p < 1) frame = requestAnimationFrame(step);
    };
    show(0);
    frame = requestAnimationFrame(step);
    return () => { cancelAnimationFrame(frame); node.nodeValue = text; };
  }, [text, delay]);

  return <span ref={ref}>{text}</span>;
}
