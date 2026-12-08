import { BarChart3, File, FileText, Table2 } from "lucide-react";

export default function TypeIcon({
  type,
  size = 16,
  strokeWidth = 1.8,
  className,
}: {
  type: string;
  size?: number;
  strokeWidth?: number;
  className?: string;
}) {
  const props = { size, strokeWidth, className };

  switch (type) {
    case "chart":
      return <BarChart3 {...props} />;
    case "csv":
    case "excel":
      return <Table2 {...props} />;
    case "pdf":
    case "report":
      return <FileText {...props} />;
    default:
      return <File {...props} />;
  }
}
