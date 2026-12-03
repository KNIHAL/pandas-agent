import {
  Clock3,
  Database,
  File,
  Package,
  Settings,
  HelpCircle,
  Plus,
} from "lucide-react";

export const sidebarItems = [
  { label: "History", icon: Clock3 },
  { label: "Data Resources", icon: Database },
  { label: "Files", icon: File },
  { label: "Artifacts", icon: Package },
];

export const sidebarBottomItems = [
  { label: "Settings", icon: Settings, href: "/settings" },
  { label: "Help", icon: HelpCircle },
];

export const newAnalysis = {
  label: "New Analysis",
  icon: Plus,
};
