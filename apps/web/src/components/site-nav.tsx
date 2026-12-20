"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function SiteNav() {
  const pathname = usePathname();
  if (pathname === "/") return null;

  const isAasra = pathname.startsWith("/aasra");
  const isSaathi = pathname.startsWith("/saathi");

  return (
    <nav aria-label="Solstice" className="border-b border-night-line bg-navy text-frost">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-2.5 px-4 py-2">
        <Link href="/" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
          ← Back to home
        </Link>
        {isSaathi && (
          <Link href="/aasra/report" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
            Aasra
          </Link>
        )}
        {isAasra && (
          <Link href="/saathi/dashboard" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
            Saathi
          </Link>
        )}
        {!isSaathi && !isAasra && (
          <>
            <Link href="/saathi/dashboard" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
              Admin dashboard
            </Link>
            <Link href="/aasra/report" className={cn(buttonVariants({ variant: "dark", size: "sm" }))}>
              Aasra
            </Link>
          </>
        )}
      </div>
    </nav>
  );
}
