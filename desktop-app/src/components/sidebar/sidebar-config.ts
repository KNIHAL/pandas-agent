import {
  Clock3,
  Database,
  Package,
  Settings,
  HelpCircle,
  Plus,
} from "lucide-react";

export const sidebarItems = [
  { label: "History", icon: Clock3 },
  { label: "Data", icon: Database, href: "/data" },
  { label: "Artifacts", icon: Package, href: "/artifacts" },
];

export const sidebarBottomItems = [
  { label: "Settings", icon: Settings, href: "/settings" },
  { label: "Help", icon: HelpCircle },
];

export const newAnalysis = {
  label: "New Analysis",
  icon: Plus,
};
