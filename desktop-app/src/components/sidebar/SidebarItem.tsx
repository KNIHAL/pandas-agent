"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { LucideIcon } from "lucide-react";

interface SidebarItemProps {
    label: string;
    icon: LucideIcon;
    collapsed: boolean;
    href?: string;
}

export function SidebarItem({
    label,
    icon: Icon,
    collapsed,
    href,
}: SidebarItemProps) {
    const pathname = usePathname();
    const active = href ? pathname === href : false;

    const className = `group flex w-full items-center rounded-lg
        px-3 py-2.5 text-sm transition-all duration-150
        active:scale-[0.99]
        focus:outline-none focus:ring-1 focus:ring-accent/20
        ${active
            ? "bg-surface-elevated text-text-primary"
            : "text-text-secondary hover:bg-surface-hover hover:text-text-primary"
        }
        ${collapsed ? "justify-center" : "gap-3"}`;

    const content = (
        <>
            <Icon
                size={18}
                strokeWidth={1.8}
                className="shrink-0 transition-colors group-hover:text-text-primary"
            />

            {!collapsed && (
                <span className="truncate">
                    {label}
                </span>
            )}
        </>
    );

    if (href) {
        return (
            <Link href={href} title={collapsed ? label : undefined} className={className}>
                {content}
            </Link>
        );
    }

    return (
        <button title={collapsed ? label : undefined} className={className}>
            {content}
        </button>
    );
}
