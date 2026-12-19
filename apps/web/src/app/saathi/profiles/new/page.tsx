"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ProtectedRoute } from "@/components/protected-route";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  createElderlyProfile,
  type ConsentStatus,
  type PreferredLanguage,
} from "@/features/saathi/api";
import { useAuth } from "@/lib/auth";

export default function NewProfilePage() {
  const { token } = useAuth();
  const router = useRouter();

  const [name, setName] = React.useState("");
  const [preferredLanguage, setPreferredLanguage] =
    React.useState<PreferredLanguage>("en");
  const [timezone, setTimezone] = React.useState("Asia/Kolkata");
  const [location, setLocation] = React.useState("");
  const [consentStatus, setConsentStatus] =
    React.useState<ConsentStatus>("granted");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setSubmitting(true);
    try {
      const created = await createElderlyProfile(token, {
        name: name.trim(),
        preferred_language: preferredLanguage,
        timezone: timezone.trim(),
        location: location.trim() || undefined,
        consent_status: consentStatus,
      });
      router.push(`/saathi/profiles/${created.profile_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create profile.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <div className="mx-auto max-w-2xl space-y-6">
          <Link
            href="/saathi/dashboard"
            className="inline-flex items-center gap-2 text-sm font-medium text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to Dashboard
          </Link>

          <Card>
            <CardHeader>
              <CardTitle>Add Elderly Profile</CardTitle>
              <CardDescription>
                Register a senior family member so you can configure emergency contacts and check-in preferences.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit} className="space-y-4">
                {error && (
                  <div
                    role="alert"
                    className="rounded-xl border border-[#E5B8B0] bg-[#FDF2F0] px-4 py-3 text-sm text-[#8B2618]"
                  >
                    {error}
                  </div>
                )}

                <div className="space-y-1.5">
                  <label
                    htmlFor="elder-name"
                    className="block text-sm font-semibold text-[var(--foreground)]"
                  >
                    Full name
                  </label>
                  <input
                    id="elder-name"
                    type="text"
                    required
                    minLength={2}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Kamla Devi"
                    className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                  />
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <label
                      htmlFor="language"
                      className="block text-sm font-semibold text-[var(--foreground)]"
                    >
                      Preferred language
                    </label>
                    <select
                      id="language"
                      value={preferredLanguage}
                      onChange={(e) =>
                        setPreferredLanguage(e.target.value as PreferredLanguage)
                      }
                      className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                    >
                      <option value="en">English</option>
                      <option value="hi">Hindi (हिन्दी)</option>
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <label
                      htmlFor="timezone"
                      className="block text-sm font-semibold text-[var(--foreground)]"
                    >
                      Timezone
                    </label>
                    <input
                      id="timezone"
                      type="text"
                      required
                      value={timezone}
                      onChange={(e) => setTimezone(e.target.value)}
                      placeholder="Asia/Kolkata"
                      className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="location"
                    className="block text-sm font-semibold text-[var(--foreground)]"
                  >
                    Location (optional)
                  </label>
                  <input
                    id="location"
                    type="text"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="Indiranagar, Bengaluru"
                    className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                  />
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="consent"
                    className="block text-sm font-semibold text-[var(--foreground)]"
                  >
                    Explicit consent status
                  </label>
                  <select
                    id="consent"
                    value={consentStatus}
                    onChange={(e) =>
                      setConsentStatus(e.target.value as ConsentStatus)
                    }
                    className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                  >
                    <option value="granted">Granted — Elder has explicitly consented</option>
                    <option value="pending">Pending — Awaiting confirmation</option>
                    <option value="revoked">Revoked</option>
                  </select>
                </div>

                <div className="flex justify-end gap-3 pt-2">
                  <Link href="/saathi/dashboard">
                    <Button type="button" variant="outline">
                      Cancel
                    </Button>
                  </Link>
                  <Button type="submit" disabled={submitting}>
                    {submitting ? "Creating..." : "Create Profile"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      </AppShell>
    </ProtectedRoute>
  );
}
