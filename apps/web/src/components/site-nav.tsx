"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function SiteNav() {
  const pathname = usePathname();
  if (pathname === "/") return null;

  return (
    <nav aria-label="Solstice" className="border-b border-night-line bg-navy text-frost">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-2.5 px-4 py-2">
        <Link href="/" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
          ← Back to home
        </Link>
        <Link href="/aasra/control" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
          Control Room (Admin Demo)
        </Link>
        <Link href="/aasra/shelters" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
          Shelters
        </Link>
        <Link href="/aasra/report" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
          Report Someone (Public)
        </Link>
        <Link href="/saathi/dashboard" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
          Saathi (Family Demo)
        </Link>
        <Link href="/saathi/voice" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
          Voice Agent
        </Link>
      </div>
    </nav>
  );
}
