"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";

export function SiteNav() {
  const { user } = useAuth();
  const pathname = usePathname();
  const links = [
    { href: "/", label: "Winter Today", active: pathname === "/" },
    { href: "/saathi/dashboard", label: "Saathi", active: pathname.startsWith("/saathi") },
    { href: "/aasra/report", label: "Aasra", active: pathname.startsWith("/aasra") && !pathname.startsWith("/aasra/control") },
    ...(user?.role === "ADMIN" ? [{ href: "/aasra/control", label: "Control room", active: pathname.startsWith("/aasra/control") }] : []),
  ];
  return (
    <nav aria-label="Aasra One" className="border-b border-[var(--border)] bg-[var(--foreground)] text-sm text-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-5 gap-y-1 px-4 py-2">
        <span className="font-bold">Aasra One</span>
        {links.map((l) => (
          <Link key={l.href} href={l.href} aria-current={l.active ? "page" : undefined} className={l.active ? "font-semibold underline underline-offset-4" : "opacity-85 hover:opacity-100"}>
            {l.label}
          </Link>
        ))}
      </div>
    </nav>
  );
}
