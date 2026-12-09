/** Causly Analyst mark: a dot (cause) leading to a ring (effect). Same shapes as src/app/icon.svg. */
export default function LogoMark({ size = 40 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" className="shrink-0">
      <rect width="32" height="32" rx="7" fill="#c23d12" />
      <circle cx="8.5" cy="16" r="3" fill="#fff8f2" />
      <path d="M13.5 16h3.5" stroke="#fff8f2" strokeWidth="2.2" strokeLinecap="round" />
      <circle cx="23" cy="16" r="4.4" fill="none" stroke="#fff8f2" strokeWidth="2.4" />
    </svg>
  );
}
