import Link from 'next/link';
import type { ReactNode } from 'react';
import { InvestigationDemo } from '@/components/landing/investigation-demo';
import { appName, releasesUrl, repoUrl, siteDescription, siteUrl } from '@/lib/shared';

// Structured data for search engines. No ratings or download links until they are real.
const jsonLd = {
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'WebSite',
      '@id': `${siteUrl}/#website`,
      url: siteUrl,
      name: appName,
      description: siteDescription,
      inLanguage: 'en',
    },
    {
      '@type': 'SoftwareApplication',
      '@id': `${siteUrl}/#software`,
      name: appName,
      url: siteUrl,
      description: siteDescription,
      applicationCategory: 'BusinessApplication',
      operatingSystem: 'Windows',
      isAccessibleForFree: true,
      license: 'https://opensource.org/licenses/MIT',
      codeRepository: repoUrl,
      offers: { '@type': 'Offer', price: '0', priceCurrency: 'USD' },
      author: { '@type': 'Organization', name: 'Causly', url: 'https://causly.in' },
    },
  ],
};

const points = [
  {
    title: 'Your tables stay local.',
    body: 'The model sees column names and small query results. Your rows are read and computed on your own machine.',
  },
  {
    title: 'Numbers come from code.',
    body: 'Every figure is computed by pandas, numpy or DuckDB. The model writes the question and the code, not the answers.',
  },
  {
    title: 'Investigations have limits.',
    body: 'Each run follows hypothesis, test, evidence, finding, inside a fixed budget. The Stop button ends it and the app stops calling the model.',
  },
  {
    title: 'You bring the key.',
    body: 'Use Gemini, Claude or Groq with your own API key. There is no hosted service and no local model to install.',
  },
];

const sandbox = [
  { label: 'allowed', value: 'pandas, numpy, matplotlib, duckdb' },
  { label: 'blocked', value: 'shell, subprocess, network access, secrets, package installs' },
  { label: 'checked', value: 'AST validation, then a subprocess with time and memory limits' },
];

const runtimeFacts = [
  'The local runtime listens on 127.0.0.1 only and needs a random access token that changes on every launch.',
  'API keys and data source credentials are encrypted at rest, with the key kept in the credential store of your operating system.',
  'The runtime exits when the app that started it exits.',
];

const sourceSteps = `# terminal 1: the runtime
git clone ${repoUrl}.git
cd causly-analyst
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
python -m desktop_runtime.main

# terminal 2: the app
cd desktop-app
npm install
npm run dev`;

function Split({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-20 border-t border-fd-border py-16 lg:py-[88px]">
      <div className="grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14">
        <h2 className="max-w-[16ch] font-display text-[length:clamp(2.1rem,4vw,3.1rem)] leading-[1.08] tracking-[-0.01em]">
          {title}
        </h2>
        <div>{children}</div>
      </div>
    </section>
  );
}

function GetRow({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="grid gap-3.5 border-t border-fd-border py-9 md:grid-cols-[15rem_minmax(0,1fr)] md:gap-10">
      <h3 className="font-display text-[1.6rem] leading-[1.15]">{title}</h3>
      <div>{children}</div>
    </div>
  );
}

export default function HomePage() {
  return (
    <main className="flex-1 text-[1.0625rem] leading-relaxed">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, '\\u003c') }}
      />
      <div className="mx-auto w-full max-w-[1120px] px-6">
        {/* Hero */}
        <section className="grid items-center gap-10 py-8 lg:min-h-[calc(100svh-3.5rem)] lg:grid-cols-[minmax(0,1fr)_minmax(0,1.08fr)] lg:gap-12 lg:py-10">
          <div>
            <h1 className="mb-5 font-display text-[length:clamp(2.6rem,5vw,4.4rem)] leading-[1.02] tracking-[-0.012em]">
              An AI analyst that shows its work.
            </h1>
            <p className="mb-7 max-w-[34rem] text-[1.1rem] text-fd-muted-foreground">
              Causly Analyst is an open-source desktop app. Connect your data, ask a question, and
              it investigates: it forms a hypothesis, tests it with real computation, and reports a
              finding with the evidence.
            </p>
            <div className="mb-5 flex flex-wrap gap-3">
              <a
                href={releasesUrl}
                className="inline-block rounded bg-fd-primary px-5 py-3 text-[1.02rem] font-semibold text-fd-primary-foreground hover:brightness-110"
              >
                Download for Windows
              </a>
              <Link
                href="/docs"
                className="inline-block rounded border border-fd-foreground px-5 py-3 text-[1.02rem] font-semibold hover:bg-fd-foreground hover:text-fd-background"
              >
                Read the docs
              </Link>
            </div>
            <p className="max-w-[32rem] text-[0.92rem] text-subtle">
              In active development. Free, MIT licensed, and you bring your own Gemini, Claude or
              Groq key.
            </p>
          </div>
          <InvestigationDemo />
        </section>

        <Split id="why" title="What the model sees, and what it does not.">
          <div className="grid gap-x-12 gap-y-10 sm:grid-cols-2">
            {points.map((p) => (
              <div key={p.title}>
                <h3 className="mb-2 font-display text-[1.55rem] leading-[1.15]">{p.title}</h3>
                <p className="max-w-[40ch] text-fd-muted-foreground">{p.body}</p>
              </div>
            ))}
          </div>
        </Split>

        <Split id="data" title="Works with the data you already have.">
          <p className="mb-4 font-display text-[1.35rem] leading-normal">
            CSV, Excel, PostgreSQL, MySQL, Snowflake, BigQuery, Google Analytics 4, Mixpanel,
            Stripe, Shopify, WooCommerce, Salesforce, HubSpot, QuickBooks, Notion, Slack, Google
            Drive and Microsoft Teams.
          </p>
          <p className="max-w-[44ch] text-[0.95rem] text-subtle">
            Drop files into your data folder, or add a connection on the Data page. Some connectors
            have only been tested against mocked APIs so far and still need checks with live
            accounts. See{' '}
            <Link href="/docs/guides/connectors" className="underline underline-offset-4">
              the connectors guide
            </Link>
            .
          </p>
        </Split>

        <Split id="safety" title="Code the agent writes runs in a sandbox.">
          <dl className="mb-7 rounded border border-fd-border bg-fd-card font-mono text-[0.9rem] leading-relaxed">
            {sandbox.map((row, i) => (
              <div
                key={row.label}
                className={`grid gap-0.5 px-4 py-3 sm:grid-cols-[6rem_minmax(0,1fr)] sm:gap-4 ${
                  i > 0 ? 'border-t border-fd-border/60' : ''
                }`}
              >
                <dt className="text-subtle">{row.label}</dt>
                <dd className="m-0">{row.value}</dd>
              </div>
            ))}
          </dl>
          <ul className="m-0 list-none p-0 text-fd-muted-foreground">
            {runtimeFacts.map((f) => (
              <li
                key={f}
                className="relative max-w-[48ch] py-1.5 pl-[18px] before:absolute before:left-0 before:top-[0.95em] before:h-px before:w-2 before:bg-subtle"
              >
                {f}
              </li>
            ))}
          </ul>
        </Split>

        <section id="get" className="scroll-mt-20 border-t border-fd-border pt-16 lg:pt-[88px]">
          <h2 className="pb-6 font-display text-[length:clamp(2.1rem,4vw,3.1rem)] leading-[1.08] tracking-[-0.01em]">
            Get Causly Analyst.
          </h2>
          <GetRow title="Windows installer">
            <p className="mb-4 max-w-[52ch] text-fd-muted-foreground">
              The first installer, version 0.1.0, is still being tested. When it is ready it will be
              on the Releases page.
            </p>
            <a
              href={releasesUrl}
              className="inline-block rounded bg-fd-primary px-5 py-3 text-[1.02rem] font-semibold text-fd-primary-foreground hover:brightness-110"
            >
              Open Releases
            </a>
          </GetRow>
          <GetRow title="Run from source">
            <p className="mb-4 max-w-[52ch] text-fd-muted-foreground">
              Needs Python 3.12 or newer and Node.js 20.9 or newer. Add your API key on the Settings
              page. The{' '}
              <Link href="/docs/getting-started/installation" className="underline underline-offset-4">
                installation guide
              </Link>{' '}
              has the details.
            </p>
            <pre className="m-0 overflow-x-auto rounded border border-fd-border bg-fd-card px-[18px] py-4 font-mono text-[0.85rem] leading-[1.65]">
              {sourceSteps.split('\n').map((line, i) => (
                <span key={i} className={line.startsWith('#') ? 'block text-subtle' : 'block'}>
                  {line || ' '}
                </span>
              ))}
            </pre>
          </GetRow>
          <GetRow title="macOS and Linux">
            <p className="max-w-[52ch] text-fd-muted-foreground">
              Planned, not built yet. The packaging script for the runtime only supports Windows
              today.
            </p>
          </GetRow>
        </section>
      </div>
    </main>
  );
}
