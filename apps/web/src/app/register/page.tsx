"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { HeartHandshake, UserPlus } from "lucide-react";
import { useAuth } from "@/lib/auth";
import type { UserRole } from "@/lib/http";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export default function RegisterPage() {
  const { register, confirmRegistration, login, user, authConfig } = useAuth();
  const router = useRouter();

  const [name, setName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [role, setRole] = React.useState<UserRole>("FAMILY");
  const [verificationCode, setVerificationCode] = React.useState("");
  const [needsConfirmation, setNeedsConfirmation] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  React.useEffect(() => {
    if (user) {
      router.replace("/saathi/dashboard");
    }
  }, [user, router]);

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const result = await register({
        email: email.trim(),
        password,
        name: name.trim(),
        role,
      });
      if (result.requiresConfirmation) {
        setNeedsConfirmation(true);
      } else {
        router.push("/saathi/dashboard");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await confirmRegistration(email.trim(), verificationCode.trim());
      await login(email.trim(), password);
      router.push("/saathi/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--background)] px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center text-center">
          <Link href="/" className="mb-3 flex items-center gap-2.5">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[var(--accent)] text-white shadow-sm">
              <HeartHandshake className="h-6 w-6" aria-hidden="true" />
            </div>
            <span className="text-xl font-bold tracking-tight text-[var(--foreground)]">
              SAATHI
            </span>
          </Link>
          <Badge variant="navy">
            <UserPlus className="h-3 w-3" aria-hidden="true" />
            {authConfig?.mode === "cognito" ? "Cognito Registration" : "Family Onboarding"}
          </Badge>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>
              {needsConfirmation ? "Verify your email" : "Create your SAATHI account"}
            </CardTitle>
            <CardDescription>
              {needsConfirmation
                ? "Enter the 6-digit verification code sent to your email by Amazon Cognito."
                : "Register as a family caregiver to manage elderly profiles and emergency contacts."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {error && (
              <div
                role="alert"
                className="mb-4 rounded-xl border border-[#E5B8B0] bg-[#FDF2F0] px-4 py-3 text-sm text-[#8B2618]"
              >
                {error}
              </div>
            )}

            {!needsConfirmation ? (
              <form onSubmit={handleRegister} className="space-y-4">
                <div className="space-y-1.5">
                  <label
                    htmlFor="name"
                    className="block text-sm font-semibold text-[var(--foreground)]"
                  >
                    Full name
                  </label>
                  <input
                    id="name"
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Asha Sharma"
                    className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm text-[var(--foreground)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                  />
                </div>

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
                    Password (min 8–10 characters)
                  </label>
                  <input
                    id="password"
                    type="password"
                    required
                    minLength={8}
                    autoComplete="new-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Create a strong password"
                    className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm text-[var(--foreground)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                  />
                </div>

                {authConfig?.mode !== "cognito" && (
                  <div className="space-y-1.5">
                    <label
                      htmlFor="role"
                      className="block text-sm font-semibold text-[var(--foreground)]"
                    >
                      Account role
                    </label>
                    <select
                      id="role"
                      value={role}
                      onChange={(e) => setRole(e.target.value as UserRole)}
                      className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm text-[var(--foreground)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                    >
                      <option value="FAMILY">FAMILY (Caregiver)</option>
                      <option value="ADMIN">ADMIN (Platform Oversight)</option>
                    </select>
                  </div>
                )}

                <Button type="submit" className="w-full" disabled={submitting}>
                  {submitting ? "Creating account..." : "Create account"}
                </Button>
              </form>
            ) : (
              <form onSubmit={handleConfirm} className="space-y-4">
                <div className="space-y-1.5">
                  <label
                    htmlFor="code"
                    className="block text-sm font-semibold text-[var(--foreground)]"
                  >
                    Verification code
                  </label>
                  <input
                    id="code"
                    type="text"
                    required
                    value={verificationCode}
                    onChange={(e) => setVerificationCode(e.target.value)}
                    placeholder="123456"
                    className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm text-[var(--foreground)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                  />
                </div>
                <Button type="submit" className="w-full" disabled={submitting}>
                  {submitting ? "Verifying..." : "Verify and continue"}
                </Button>
              </form>
            )}

            <p className="mt-5 text-center text-sm text-[var(--muted-foreground)]">
              Already registered?{" "}
              <Link
                href="/login"
                className="font-semibold text-[var(--accent)] hover:underline"
              >
                Sign in
              </Link>
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
