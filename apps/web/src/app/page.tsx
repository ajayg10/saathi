import Link from "next/link";
import {
  Cloud,
  HeartHandshake,
  Lock,
  PhoneCall,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { SystemStatusCard } from "@/components/system-status-card";

const ROADMAP_MODULES = [
  {
    title: "Identity & Care Circle Access",
    description:
      "Amazon Cognito user pools provisioned for elders, family caregivers, and responders.",
    status: "Infrastructure Ready",
    icon: Lock,
  },
  {
    title: "AI Safety Companion",
    description:
      "Conversational check-ins and calm triage assistance planned for upcoming phases.",
    status: "Planned",
    icon: Sparkles,
  },
  {
    title: "Emergency Escalation & Telephony",
    description:
      "Automated multi-channel alerts and voice escalation workflows for urgent events.",
    status: "Planned",
    icon: PhoneCall,
  },
];

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col">
      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-[var(--border)] bg-[var(--background)]/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent)] text-white shadow-sm">
              <HeartHandshake className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <span className="block text-lg font-bold tracking-tight text-[var(--foreground)]">
                SAATHI
              </span>
              <span className="block text-xs font-medium text-[var(--muted-foreground)]">
                Elderly Safety Platform
              </span>
            </div>
          </div>

          <nav aria-label="Primary" className="hidden items-center gap-6 sm:flex">
            <a
              href="#overview"
              className="text-sm font-medium text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)]"
            >
              Overview
            </a>
            <a
              href="#telemetry"
              className="text-sm font-medium text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)]"
            >
              System Status
            </a>
            <a
              href="#architecture"
              className="text-sm font-medium text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)]"
            >
              Architecture
            </a>
          </nav>

          <div className="flex items-center gap-3">
            <Link href="/login">
              <Button variant="ghost" size="sm">
                Sign in
              </Button>
            </Link>
            <Link href="/dashboard">
              <Button size="sm">Caregiver Portal</Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main id="main-content" className="flex-1">
        {/* Hero / Overview Section */}
        <section
          id="overview"
          className="border-b border-[var(--border)] bg-[var(--surface)]/60"
        >
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8">
            <div className="grid items-start gap-10 lg:grid-cols-12">
              <div className="space-y-6 lg:col-span-7">
                <Badge>
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Calm, Accessible Care Infrastructure
                </Badge>

                <h1 className="text-3xl font-bold tracking-tight text-[var(--foreground)] sm:text-4xl lg:text-[2.65rem] lg:leading-[1.15]">
                  Dependable safety &amp; emergency response built for elders
                  and their families.
                </h1>

                <p className="max-w-2xl text-base leading-relaxed text-[var(--muted-foreground)] sm:text-lg">
                  SAATHI is designed to feel calm, clear, and trustworthy.
                  Phase 0 establishes the core monorepo, accessible web shell,
                  FastAPI service foundation, and AWS serverless infrastructure
                  in <code className="font-mono text-sm">ap-south-1</code>.
                </p>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <Link href="/register">
                    <Button size="lg">Get Started</Button>
                  </Link>
                  <Link href="/dashboard">
                    <Button variant="outline" size="lg">
                      Open Caregiver Dashboard
                    </Button>
                  </Link>
                </div>
              </div>

              <div id="telemetry" className="lg:col-span-5">
                <SystemStatusCard />
              </div>
            </div>
          </div>
        </section>

        {/* Foundation & Readiness Section */}
        <section
          id="architecture"
          className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8"
        >
          <div className="mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div className="space-y-2">
              <h2 className="text-2xl font-bold tracking-tight text-[var(--foreground)]">
                Platform Foundation
              </h2>
              <p className="max-w-2xl text-sm leading-relaxed text-[var(--muted-foreground)] sm:text-base">
                Core services and AWS resources provisioned for Phase 0.
                Authentication, AI, telephony, and emergency workflows will be
                layered cleanly onto this base in subsequent phases.
              </p>
            </div>
            <div className="flex items-center gap-2 text-xs font-medium text-[var(--muted-foreground)]">
              <Cloud className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
              <span>AWS Region: ap-south-1 (Mumbai)</span>
            </div>
          </div>

          <div className="grid gap-6 md:grid-cols-3">
            {ROADMAP_MODULES.map((mod) => {
              const Icon = mod.icon;
              return (
                <Card key={mod.title} className="flex flex-col justify-between">
                  <CardHeader>
                    <div className="mb-3 flex items-center justify-between gap-2">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent-soft)] text-[var(--accent-strong)]">
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <Badge
                        variant={
                          mod.status === "Infrastructure Ready"
                            ? "default"
                            : "outline"
                        }
                      >
                        {mod.status}
                      </Badge>
                    </div>
                    <CardTitle>{mod.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <CardDescription>{mod.description}</CardDescription>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-[var(--border)] bg-[var(--surface)]/70">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-2 px-4 py-6 text-xs text-[var(--muted-foreground)] sm:flex-row sm:items-center sm:px-6 lg:px-8">
          <p className="font-medium text-[var(--foreground)]">
            SAATHI · Elderly Safety &amp; Emergency Response Platform
          </p>
          <p>Phase 0 Foundation · Next.js + FastAPI + AWS SAM (ap-south-1)</p>
        </div>
      </footer>
    </div>
  );
}
