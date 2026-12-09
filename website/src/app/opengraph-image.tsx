import { ImageResponse } from 'next/og';

export const alt = 'Causly Analyst: an AI analyst that shows its work';
export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';

/** The cover image used when the site is shared (Open Graph and social cards). */
export default function OpengraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          width: '100%',
          height: '100%',
          padding: '72px 80px',
          background: '#f3efe6',
          color: '#1b1a17',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center' }}>
          <svg width="64" height="64" viewBox="0 0 32 32">
            <rect width="32" height="32" rx="7" fill="#c23d12" />
            <circle cx="8.5" cy="16" r="3" fill="#fff8f2" />
            <path d="M13.5 16h3.5" stroke="#fff8f2" strokeWidth="2.2" strokeLinecap="round" />
            <circle cx="23" cy="16" r="4.4" fill="none" stroke="#fff8f2" strokeWidth="2.4" />
          </svg>
          <div style={{ display: 'flex', marginLeft: 20, fontSize: 38, fontWeight: 600 }}>
            Causly Analyst
          </div>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <div
            style={{
              display: 'flex',
              fontSize: 92,
              fontWeight: 700,
              lineHeight: 1.04,
              letterSpacing: -2,
              maxWidth: 940,
            }}
          >
            An AI analyst that shows its work.
          </div>
          <div style={{ display: 'flex', marginTop: 28, fontSize: 32, color: '#5e5a50' }}>
            Open-source desktop data analyst. Bring your own key.
          </div>
        </div>
      </div>
    ),
    { ...size },
  );
}
