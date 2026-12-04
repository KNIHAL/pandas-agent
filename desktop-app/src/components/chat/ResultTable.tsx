export function tryParseRows(content: string): Record<string, unknown>[] | null {
  try {
    const parsed = JSON.parse(content);
    if (Array.isArray(parsed?.rows) && parsed.rows.length > 0) return parsed.rows;
    if (Array.isArray(parsed) && parsed.length > 0 && typeof parsed[0] === "object") return parsed;
  } catch {
    /* not JSON */
  }
  return null;
}

export default function ResultTable({ rows }: { rows: Record<string, unknown>[] }) {
  const columns = Object.keys(rows[0]);
  const shown = rows.slice(0, 20);

  return (
    <div className="overflow-x-auto rounded-md border border-border">
      <table className="w-full text-xs">
        <thead className="bg-surface-elevated">
          <tr>
            {columns.map((c) => (
              <th key={c} className="px-2.5 py-1.5 text-left font-medium text-text-secondary">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shown.map((row, i) => (
            <tr key={i} className="border-t border-border-subtle">
              {columns.map((c) => (
                <td key={c} className="px-2.5 py-1.5 font-mono text-text-primary">
                  {String(row[c])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > shown.length && (
        <div className="border-t border-border-subtle px-2.5 py-1.5 text-[11px] text-text-muted">
          +{rows.length - shown.length} more rows
        </div>
      )}
    </div>
  );
}
