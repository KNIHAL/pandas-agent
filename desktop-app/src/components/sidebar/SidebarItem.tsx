"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { LucideIcon } from "lucide-react";

interface SidebarItemProps {
  label: string;
  icon: LucideIcon;
  href?: string;
  onClick?: () => void;
  primary?: boolean;
}

export function SidebarItem({
  label,
  icon: Icon,
  href,
  onClick,
  primary,
}: SidebarItemProps) {
  const pathname = usePathname();
  const active = href ? pathname === href : false;

  const className = `relative flex w-full items-center rounded-lg text-sm
    transition-colors duration-150 focus:outline-none focus-visible:ring-1 focus-visible:ring-accent
    ${
      primary
        ? "bg-accent text-accent-foreground hover:brightness-110"
        : active
          ? "bg-surface-elevated text-text-primary"
          : "text-text-secondary hover:bg-surface-hover hover:text-text-primary"
    }`;

  const content = (
    <>
      {active && (
        <span className="absolute -left-3 top-2 bottom-2 w-0.5 rounded-r bg-accent" />
      )}
      <span className="grid h-10 w-10 shrink-0 place-items-center">
        <Icon size={17} strokeWidth={primary ? 2.2 : 1.8} />
      </span>
      <span className="whitespace-nowrap font-medium opacity-0 transition-opacity duration-200 group-hover/rail:opacity-100 group-hover/rail:delay-100">
        {label}
      </span>
    </>
  );

  if (href) {
    return (
      <Link href={href} className={className}>
        {content}
      </Link>
    );
  }

  return (
    <button onClick={onClick} className={className}>
      {content}
    </button>
  );
}
