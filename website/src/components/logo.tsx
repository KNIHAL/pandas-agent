/**
 * The Causly Analyst mark: a filled dot (cause) leading to a ring (effect), on the accent colour.
 * The same shapes are in src/app/icon.svg, apple-icon.tsx and opengraph-image.tsx with literal colours.
 */
export function LogoMark({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" className="shrink-0">
      <rect width="32" height="32" rx="7" fill="var(--color-fd-primary)" />
      <circle cx="8.5" cy="16" r="3" fill="var(--color-fd-primary-foreground)" />
      <path
        d="M13.5 16h3.5"
        stroke="var(--color-fd-primary-foreground)"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <circle
        cx="23"
        cy="16"
        r="4.4"
        fill="none"
        stroke="var(--color-fd-primary-foreground)"
        strokeWidth="2.4"
      />
    </svg>
  );
}
