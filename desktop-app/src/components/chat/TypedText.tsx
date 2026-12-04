"use client";

import { useEffect, useMemo, useState } from "react";

/**
 * Reveals text word by word. The runtime sends the answer in one piece,
 * so this is a visual effect only; `animate` is read once on mount, which
 * keeps already-loaded turns static.
 */
export default function TypedText({
  text,
  animate,
}: {
  text: string;
  animate: boolean;
}) {
  const words = useMemo(() => text.split(/(\s+)/), [text]);
  const [shown, setShown] = useState(() => {
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    return animate && !reduced ? 0 : words.length;
  });

  const total = words.length;
  const typing = shown < total;

  useEffect(() => {
    if (shown >= total) return;
    const step = Math.max(2, Math.ceil(total / 70));
    const id = setTimeout(() => setShown((s) => Math.min(total, s + step)), 24);
    return () => clearTimeout(id);
  }, [shown, total]);

  return (
    <p className="whitespace-pre-wrap text-[15px] leading-relaxed text-text-primary">
      {words.slice(0, shown).join("")}
      {typing && <span className="caret" />}
    </p>
  );
}
