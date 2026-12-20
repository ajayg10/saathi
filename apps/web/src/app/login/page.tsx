"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { HeartHandshake, Lock, Sparkles } from "lucide-react";
import { devSeedDemoAccounts } from "@/lib/http";
import { useAuth } from "@/lib/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export default function LoginPage() {
  const { login, authConfig } = useAuth();
  const router = useRouter();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      router.push("/saathi/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoLogin = async (demoEmail: string, demoPassword: string, next = "/saathi/dashboard") => {
    setError(null);
    setSubmitting(true);
    try {
      if (authConfig?.mode !== "cognito") {
        await devSeedDemoAccounts();
      }
      await login(demoEmail, demoPassword);
      router.push(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--background)] px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center text-center">
          <Link href="/" className="mb-3 flex items-center gap-2.5">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-navy text-frost">
              <HeartHandshake className="h-6 w-6" aria-hidden="true" />
            </div>
            <span className="text-xl font-bold tracking-tight text-[var(--foreground)]">
              SAATHI
            </span>
          </Link>
          <Badge variant="navy">
            <Lock className="h-3 w-3" aria-hidden="true" />
            {authConfig?.mode === "cognito" ? "Amazon Cognito" : "Local Dev Auth"}
          </Badge>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Sign in to your care portal</CardTitle>
            <CardDescription>
              Access your family&apos;s elderly safety profiles, emergency contacts, and check-in schedules.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div
                  role="alert"
                  className="rounded-xl border border-bad-line bg-bad-fill px-4 py-3 text-sm text-bad-text"
                >
                  {error}
                </div>
              )}

              <div className="space-y-1.5">
                <label
                  htmlFor="email"
                  className="block text-sm font-semibold text-[var(--foreground)]"
                >
                  Email address
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="asha@family.in"
                  className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm text-[var(--foreground)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                />
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="password"
                  className="block text-sm font-semibold text-[var(--foreground)]"
                >
                  Password
                </label>
                <input
                  id="password"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm text-[var(--foreground)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                />
              </div>

              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? "Signing in..." : "Sign in"}
              </Button>
              <Button
                type="button"
                variant="secondary"
                className="h-auto min-h-11 w-full whitespace-normal py-2"
                disabled={submitting}
                onClick={() =>
                  void handleDemoLogin(
                    authConfig?.mode === "cognito" ? "demo-family@saathi.demo" : "asha@saathi.demo",
                    "SaathiDemo@123",
                    "/saathi/elder"
                  )
                }
              >
                Kamla Devi · Elder demo (talk to Saathi)
              </Button>
            </form>

            <p className="mt-5 text-center text-sm text-[var(--muted-foreground)]">
              New to SAATHI?{" "}
              <Link
                href="/register"
                className="font-semibold text-[var(--accent)] hover:underline"
              >
                Create a family account
              </Link>
            </p>

            <div className="mt-6 space-y-3 border-t border-[var(--border)] pt-5">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[var(--muted-foreground)]">
                <Sparkles className="h-3.5 w-3.5 text-[var(--accent)]" aria-hidden="true" />
                One-Click Demo Access (No Signup Required)
              </div>
              {authConfig?.mode === "cognito" ? (
                <div className="grid min-w-0 gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="w-full"
                    disabled={submitting}
                    onClick={() =>
                      void handleDemoLogin("demo-family@saathi.demo", "SaathiDemo@123")
                    }
                  >
                    Family Caregiver · FAMILY Demo (Manage Elders &amp; SOS)
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="w-full"
                    disabled={submitting}
                    onClick={() => {
                      setError(null);
                      setSubmitting(true);
                      void login("demo-admin@saathi.demo", "SaathiDemo@123")
                        .then(() => router.push("/aasra/control"))
                        .catch((err) =>
                          setError(err instanceof Error ? err.message : "Demo login failed.")
                        )
                        .finally(() => setSubmitting(false));
                    }}
                  >
                    Aasra Coordinator · ADMIN Demo (Control Room &amp; Dispatch)
                  </Button>
                </div>
              ) : (
                <div className="grid gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={submitting}
                    onClick={() =>
                      void handleDemoLogin("asha@saathi.demo", "SaathiDemo@123")
                    }
                  >
                    Asha Sharma · FAMILY Demo (Pre-seeded Elders)
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={submitting}
                    onClick={() =>
                      void handleDemoLogin("vikram@saathi.demo", "SaathiDemo@123")
                    }
                  >
                    Vikram Mehta · FAMILY Demo (Pre-seeded Elders)
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={submitting}
                    onClick={() =>
                      void handleDemoLogin("admin@saathi.demo", "SaathiAdmin@123")
                    }
                  >
                    Platform Admin · ADMIN Demo (All Families Oversight)
                  </Button>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
