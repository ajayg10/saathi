"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { HeartHandshake, LayoutDashboard, LogOut, Mic, Shield, Users } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  const handleLogout = () => {
    logout();
    router.push("/login");
  };

  return (
    <div className="flex min-h-screen flex-col bg-[var(--background)]">
      <header className="sticky top-0 z-30 border-b border-night-line bg-navy text-frost">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
          <div className="flex items-center gap-6">
            <Link href="/saathi/dashboard" className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber text-navy">
                <HeartHandshake className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <span className="block font-heading text-base font-bold tracking-tight text-frost">
                  SAATHI
                </span>
                <span className="block font-mono text-xs text-sky">
                  Caregiver Portal
                </span>
              </div>
            </Link>

            <nav aria-label="Dashboard navigation" className="hidden items-center gap-2 sm:flex">
              <Link
                href="/saathi/dashboard"
                className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 font-mono text-[13px] font-bold transition-colors ${
                  pathname === "/saathi/dashboard"
                    ? "bg-ice text-navy"
                    : "text-sky hover:bg-night-line hover:text-frost"
                }`}
              >
                <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
                Dashboard
              </Link>
              <Link
                href="/saathi/profiles/new"
                className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 font-mono text-[13px] font-bold transition-colors ${
                  pathname === "/saathi/profiles/new"
                    ? "bg-ice text-navy"
                    : "text-sky hover:bg-night-line hover:text-frost"
                }`}
              >
                <Users className="h-4 w-4" aria-hidden="true" />
                Add Elder
              </Link>
              <Link
                href="/saathi/voice"
                className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 font-mono text-[13px] font-bold transition-colors ${
                  pathname === "/saathi/voice"
                    ? "bg-ice text-navy"
                    : "text-sky hover:bg-night-line hover:text-frost"
                }`}
              >
                <Mic className="h-4 w-4" aria-hidden="true" />
                Voice Agent
              </Link>
            </nav>
          </div>

          <div className="flex items-center gap-3">
            {user && (
              <div className="hidden items-center gap-2.5 sm:flex">
                <Badge variant={user.role === "ADMIN" ? "navy" : "default"}>
                  <Shield className="h-3 w-3" aria-hidden="true" />
                  {user.role}
                </Badge>
                <span className="text-sm font-medium text-frost">
                  {user.name || user.email}
                </span>
              </div>
            )}
            <Button variant="dark" size="sm" onClick={handleLogout}>
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Sign out
            </Button>
          </div>
        </div>

        {/* Mobile navigation bar */}
        <nav
          aria-label="Mobile dashboard navigation"
          className="flex items-center justify-between gap-2 border-t border-night-line px-4 py-2 sm:hidden"
        >
          <div className="flex items-center gap-2">
            <Link
              href="/saathi/dashboard"
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-mono text-xs font-bold transition-colors ${
                pathname === "/saathi/dashboard"
                  ? "bg-ice text-navy"
                  : "text-sky hover:bg-night-line hover:text-frost"
              }`}
            >
              <LayoutDashboard className="h-3.5 w-3.5" aria-hidden="true" />
              Dashboard
            </Link>
            <Link
              href="/saathi/profiles/new"
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-mono text-xs font-bold transition-colors ${
                pathname === "/saathi/profiles/new"
                  ? "bg-ice text-navy"
                  : "text-sky hover:bg-night-line hover:text-frost"
              }`}
            >
              <Users className="h-3.5 w-3.5" aria-hidden="true" />
              Add Elder
            </Link>
            <Link
              href="/saathi/voice"
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-mono text-xs font-bold transition-colors ${
                pathname === "/saathi/voice"
                  ? "bg-ice text-navy"
                  : "text-sky hover:bg-night-line hover:text-frost"
              }`}
            >
              <Mic className="h-3.5 w-3.5" aria-hidden="true" />
              Voice
            </Link>
          </div>
          {user && (
            <Badge variant={user.role === "ADMIN" ? "navy" : "default"}>
              {user.role}
            </Badge>
          )}
        </nav>
      </header>

      <main id="main-content" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        {children}
      </main>
    </div>
  );
}
