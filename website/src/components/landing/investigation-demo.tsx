'use client';

import { useEffect, useRef, useState } from 'react';

const QUESTION = 'Why did repeat orders drop last quarter?';

type Step = { kind: string; text: string; code?: boolean; finding?: boolean; delay: number };

const STEPS: Step[] = [
  { kind: 'hypothesis', text: 'Late deliveries made customers stop reordering.', delay: 900 },
  { kind: 'query', text: 'orders joined with delivery dates', code: true, delay: 900 },
  { kind: 'result', text: 'Arrived 5+ days late: 9% ordered again. On time: 21%.', delay: 1000 },
  { kind: 'test', text: 'Does it hold within each product category?', delay: 900 },
  { kind: 'result', text: 'Yes, in every category with enough orders.', delay: 900 },
  {
    kind: 'finding',
    text: 'Late delivery goes with a 12 point lower repeat rate. An association, not proof of cause.',
    finding: true,
    delay: 900,
  },
  { kind: 'artifact', text: 'Chart saved: repeat rate by delivery delay.', delay: 600 },
];

/**
 * A scripted example investigation. The text is in the server-rendered HTML; on the client it
 * types the question and reveals the steps one by one. With reduced motion it just shows everything.
 */
export function InvestigationDemo() {
  const [ready, setReady] = useState(false);
  const [typed, setTyped] = useState(QUESTION);
  const [visible, setVisible] = useState(STEPS.length);
  const [done, setDone] = useState(false);
  const [run, setRun] = useState(0);
  const timers = useRef<number[]>([]);

  useEffect(() => {
    const later = (fn: () => void, ms: number) => {
      timers.current.push(window.setTimeout(fn, ms));
    };
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const reveal = (n: number) => {
      if (n >= STEPS.length) {
        setDone(true);
        return;
      }
      setVisible(n + 1);
      later(() => reveal(n + 1), STEPS[n].delay);
    };

    const type = (i: number) => {
      setTyped(QUESTION.slice(0, i));
      if (i < QUESTION.length) later(() => type(i + 1), 28);
      else later(() => reveal(0), 500);
    };

    later(() => {
      if (reduce) {
        setTyped(QUESTION);
        setVisible(STEPS.length);
        setDone(true);
      } else {
        setTyped('');
        setVisible(0);
        setDone(false);
        later(() => type(1), 300);
      }
      setReady(true);
    }, 0);

    const pending = timers.current;
    return () => {
      pending.forEach((t) => window.clearTimeout(t));
      timers.current = [];
    };
  }, [run]);

  return (
    <div>
      <div className="rounded-md border border-fd-border bg-[radial-gradient(var(--color-fd-border)_1px,transparent_1px)] [background-size:22px_22px] p-3.5 sm:p-5">
        <div
          aria-label="Example investigation"
          role="group"
          className="rounded border border-fd-border bg-elevated px-4 pb-3 pt-4 sm:px-5 sm:pb-4 sm:pt-5"
        >
          <p className="mb-0.5 text-sm text-subtle">Question</p>
          <p className="mb-3 min-h-[2.4em] font-display text-[1.45rem] leading-tight sm:text-[1.55rem]">
            <span className={ready ? undefined : 'invisible'}>{typed}</span>
            {!done && (
              <span
                aria-hidden="true"
                className="ml-0.5 inline-block h-[1em] w-0.5 animate-[caret-blink_1s_steps(1)_infinite] bg-fd-primary align-text-bottom motion-reduce:animate-none"
              />
            )}
          </p>
          <ul className="m-0 list-none p-0 text-[0.82rem] leading-relaxed">
            {STEPS.map((s, i) => {
              const shown = ready && i < visible;
              return (
                <li
                  key={i}
                  className={`grid grid-cols-[5.4rem_minmax(0,1fr)] gap-2.5 border-t border-fd-border/60 py-[7px] transition duration-300 motion-reduce:transition-none sm:grid-cols-[6rem_minmax(0,1fr)] sm:gap-3 ${
                    shown ? 'translate-y-0 opacity-100' : 'translate-y-1.5 opacity-0'
                  }`}
                >
                  <b
                    className={`font-mono font-medium ${s.finding ? 'text-accent-text' : 'text-subtle'}`}
                  >
                    {s.kind}
                  </b>
                  <span
                    className={`${s.code ? 'font-mono' : ''} ${s.finding ? 'font-medium text-accent-text' : ''}`}
                  >
                    {s.text}
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
      <div className="mt-3 flex items-center justify-between gap-3 text-sm text-subtle">
        <span>Illustrative example. The numbers are made up.</span>
        <button
          type="button"
          onClick={() => setRun((n) => n + 1)}
          className="cursor-pointer text-fd-muted-foreground underline underline-offset-4 hover:text-fd-foreground motion-reduce:hidden"
        >
          Replay
        </button>
      </div>
    </div>
  );
}
