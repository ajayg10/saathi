"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function SiteNav() {
  const pathname = usePathname();
  if (pathname === "/") return null;
  const other = pathname.startsWith("/aasra")
    ? { href: "/saathi/dashboard", label: "Saathi" }
    : pathname.startsWith("/saathi")
      ? { href: "/aasra/report", label: "Aasra" }
      : null;
  return (
    <nav aria-label="Solstice" className="border-b border-night-line bg-navy text-frost">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-4 py-2">
        <Link href="/" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
          ← Back to home
        </Link>
        {other && (
          <Link href={other.href} className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
            {other.label}
          </Link>
        )}
      </div>
    </nav>
  );
}
