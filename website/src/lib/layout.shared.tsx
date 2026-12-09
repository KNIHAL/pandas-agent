import type { BaseLayoutProps } from 'fumadocs-ui/layouts/shared';
import { LogoMark } from '@/components/logo';
import { appName, repoUrl } from './shared';

export function baseOptions(): BaseLayoutProps {
  return {
    nav: {
      title: (
        <span className="flex items-center gap-2.5">
          <LogoMark />
          <span className="font-display text-xl tracking-tight">{appName}</span>
        </span>
      ),
    },
    githubUrl: repoUrl,
  };
}

/** The landing page also links to the docs from its top bar. */
export function homeOptions(): BaseLayoutProps {
  return {
    ...baseOptions(),
    links: [{ text: 'Docs', url: '/docs', active: 'nested-url' }],
  };
}
