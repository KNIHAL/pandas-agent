import { ExternalLink } from "lucide-react";

export default function ChartCard({ url }: { url: string }) {
  const name = decodeURIComponent((url.split("/").pop() ?? "chart").split("?")[0]);

  return (
    <div className="overflow-hidden rounded-lg border border-border bg-surface">
      <div className="flex items-center justify-between border-b border-border-subtle px-3 py-1.5">
        <span className="truncate font-mono text-[11px] text-text-secondary">{name}</span>
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          className="flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] text-text-secondary hover:bg-surface-hover hover:text-text-primary"
        >
          Open <ExternalLink size={11} />
        </a>
      </div>
      <iframe
        src={url}
        title={name}
        sandbox="allow-scripts"
        className="h-[420px] w-full bg-white"
      />
    </div>
  );
}
