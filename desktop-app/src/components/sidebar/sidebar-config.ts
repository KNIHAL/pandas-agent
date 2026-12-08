import {
  Database,
  MessagesSquare,
  Package,
  Settings,
  Plus,
} from "lucide-react";

export const sidebarItems = [
  { label: "Chats", icon: MessagesSquare, href: "/chats" },
  { label: "Data", icon: Database, href: "/data" },
  { label: "Artifacts", icon: Package, href: "/artifacts" },
];

export const sidebarBottomItems = [
  { label: "Settings", icon: Settings, href: "/settings" },
];

export const newAnalysis = {
  label: "New Analysis",
  icon: Plus,
};
