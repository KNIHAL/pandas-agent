import type { FilePreview } from "@/lib/dataApi";

function Cell({ value }: { value: unknown }) {
  if (value === null || value === undefined) {
    return <span className="text-text-muted">null</span>;
  }
  if (typeof value === "object") return <>{JSON.stringify(value)}</>;
  return <>{String(value)}</>;
}

export default function PreviewTable({ data }: { data: FilePreview }) {
  if (data.rows.length === 0) {
    return <div className="py-4 text-center text-xs text-text-secondary">This file has no rows.</div>;
  }

  return (
    <div>
      <div className="max-h-80 overflow-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-xs">
          <thead className="sticky top-0 bg-surface-elevated">
            <tr>
              {data.columns.map((c) => (
                <th key={c} className="px-2.5 py-1.5 text-left align-bottom whitespace-nowrap">
                  <div className="font-medium text-text-primary">{c}</div>
                  <div className="font-mono text-[10px] font-normal text-text-muted">
                    {data.dtypes[c]}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row, i) => (
              <tr key={i} className="border-t border-border-subtle">
                {data.columns.map((c) => (
                  <td key={c} className="px-2.5 py-1.5 font-mono whitespace-nowrap text-text-primary">
                    <Cell value={row[c]} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-1.5 font-mono text-[10px] text-text-muted">
        First {data.rows.length} {data.rows.length === 1 ? "row" : "rows"}
      </div>
    </div>
  );
}
