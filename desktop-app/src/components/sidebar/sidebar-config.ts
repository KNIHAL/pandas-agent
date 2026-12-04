import {
  Database,
  MessagesSquare,
  Package,
  Settings,
  HelpCircle,
  Plus,
} from "lucide-react";

export const sidebarItems = [
  { label: "Chats", icon: MessagesSquare, href: "/chats" },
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
