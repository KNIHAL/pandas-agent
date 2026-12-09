import { createGetUrl } from 'fumadocs-core/source';

export const appName = 'Causly Analyst';

/** The public address of the site. Preview deployments can override it with NEXT_PUBLIC_SITE_URL. */
export const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? 'https://analyst.causly.in';

export const siteTitle = 'Causly Analyst: open-source AI data analyst for your desktop';
export const siteDescription =
  'Open-source desktop AI data analyst. Connect your data, ask a question, and Causly Analyst tests hypotheses with real computation and shows the evidence.';
export const siteKeywords = [
  'AI data analyst',
  'open source data analysis',
  'desktop AI analyst',
  'analyze CSV with AI',
  'AI agent for data analysis',
  'pandas DuckDB agent',
  'bring your own API key',
  'Gemini Claude Groq',
  'Causly Analyst',
];

export const docsRoute = '/docs';
export const docsImageRoute = '/og/docs';

export const gitConfig = {
  user: 'KNIHAL',
  repo: 'causly-analyst',
  branch: 'main',
};

export const repoUrl = `https://github.com/${gitConfig.user}/${gitConfig.repo}`;
export const releasesUrl = `${repoUrl}/releases/latest`;

const getImageUrl = createGetUrl(docsImageRoute);

export function getPageImageUrl(page: { slugs: string[]; locale?: string }) {
  const segments = [...page.slugs, 'image.png'];

  return { segments, url: getImageUrl(segments, page.locale) };
}
