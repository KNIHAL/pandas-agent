import { ImageResponse } from 'next/og';

export const size = { width: 180, height: 180 };
export const contentType = 'image/png';

export default function AppleIcon() {
  return new ImageResponse(
    (
      <div style={{ display: 'flex', width: '100%', height: '100%', background: '#c23d12' }}>
        <svg width="180" height="180" viewBox="0 0 32 32">
          <circle cx="8.5" cy="16" r="3" fill="#fff8f2" />
          <path d="M13.5 16h3.5" stroke="#fff8f2" strokeWidth="2.2" strokeLinecap="round" />
          <circle cx="23" cy="16" r="4.4" fill="none" stroke="#fff8f2" strokeWidth="2.4" />
        </svg>
      </div>
    ),
    { ...size },
  );
}
