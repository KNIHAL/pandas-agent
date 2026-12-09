import Link from 'next/link';
import { repoUrl } from '@/lib/shared';

export function Footer() {
  return (
    <footer className="border-t border-fd-border py-9 text-sm text-subtle">
      <div className="mx-auto flex w-full max-w-[1120px] flex-wrap justify-between gap-x-8 gap-y-3 px-6">
        <span>Causly Analyst is open source under the MIT license. Formerly called Panda Agent.</span>
        <span className="flex gap-5">
          <Link href="/docs" className="text-fd-muted-foreground hover:text-fd-foreground">
            Docs
          </Link>
          <a href={repoUrl} className="text-fd-muted-foreground hover:text-fd-foreground">
            GitHub
          </a>
          <span>Built by Kumar at Causly.</span>
        </span>
      </div>
    </footer>
  );
}
