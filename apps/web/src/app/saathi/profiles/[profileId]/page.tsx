"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  Bell,
  Pencil,
  Phone,
  Plus,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ProtectedRoute } from "@/components/protected-route";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  addEmergencyContact,
  cancelCheckinSession,
  deactivateElderlyProfile,
  getCheckinSessionDetail,
  getCheckinSettings,
  getElderlyProfile,
  listEmergencyContacts,
  listProfileCheckinSessions,
  reorderEmergencyContacts,
  sendMockVoiceCallback,
  simulateProfileConversation,
  startManualCheckin,
  triggerManualSos,
  updateElderlyProfile,
  updateEmergencyContact,
  upsertCheckinSettings,
  type CheckinOutcome,
  type CheckinSession,
  type CheckinSessionDetail,
  type CheckinSettings,
  type ConsentStatus,
  type ContactDesignation,
  type ConversationStepResponse,
  type ConversationTurn,
  type DayOfWeek,
  type ElderlyProfile,
  type EmergencyContact,
  type PreferredLanguage,
  type VoiceCallStatus,
} from "@/features/saathi/api";
import { formatIST } from "@/lib/http";
import { VoiceCheckin } from "@/features/saathi/voice-checkin";

const SAMPLE_REPLIES: Record<PreferredLanguage, string[]> = {
  hi: ["Haan, main theek hoon", "बहुत ठंड लग रही है, हीटर खराब है", "Main gir gaya hoon, madad chahiye"],
  en: ["Yes, I am doing well", "It is very cold and my heater is broken", "I fell down, please help"],
};
import { useAuth } from "@/lib/auth";

const ALL_DAYS: { id: DayOfWeek; label: string }[] = [
  { id: "mon", label: "Mon" },
  { id: "tue", label: "Tue" },
  { id: "wed", label: "Wed" },
  { id: "thu", label: "Thu" },
  { id: "fri", label: "Fri" },
  { id: "sat", label: "Sat" },
  { id: "sun", label: "Sun" },
];

export default function ProfileDetailPage() {
  const params = useParams<{ profileId: string }>();
  const profileId = params.profileId;
  const { token } = useAuth();

  const [profile, setProfile] = React.useState<ElderlyProfile | null>(null);
  const [contacts, setContacts] = React.useState<EmergencyContact[]>([]);
  const [checkin, setCheckin] = React.useState<CheckinSettings | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  // Profile edit state
  const [editName, setEditName] = React.useState("");
  const [editLang, setEditLang] = React.useState<PreferredLanguage>("en");
  const [editTz, setEditTz] = React.useState("Asia/Kolkata");
  const [editLocation, setEditLocation] = React.useState("");
  const [editConsent, setEditConsent] = React.useState<ConsentStatus>("granted");
  const [savingProfile, setSavingProfile] = React.useState(false);

  // Add/Edit contact state
  const [editingContactId, setEditingContactId] = React.useState<string | null>(null);
  const [contactName, setContactName] = React.useState("");
  const [contactPhone, setContactPhone] = React.useState("");
  const [contactRel, setContactRel] = React.useState("");
  const [contactDesignation, setContactDesignation] =
    React.useState<ContactDesignation>("primary");
  const [contactConsent, setContactConsent] =
    React.useState<ConsentStatus>("granted");
  const [contactActive, setContactActive] = React.useState(true);
  const [savingContact, setSavingContact] = React.useState(false);

  // Check-in settings state
  const [checkinTimes, setCheckinTimes] = React.useState<string[]>(["09:00"]);
  const [newTimeInput, setNewTimeInput] = React.useState("20:00");
  const [checkinDays, setCheckinDays] = React.useState<DayOfWeek[]>(["mon", "tue", "wed", "thu", "fri", "sat", "sun"]);
  const [checkinLang, setCheckinLang] = React.useState<PreferredLanguage>("en");
  const [checkinEnabled, setCheckinEnabled] = React.useState(false);
  const [maxRetries, setMaxRetries] = React.useState(2);
  const [retryDelaySeconds, setRetryDelaySeconds] = React.useState(300);
  const [savingCheckin, setSavingCheckin] = React.useState(false);

  // Phase 2: Check-in sessions & workflow history state
  const [sessions, setSessions] = React.useState<CheckinSession[]>([]);
  const [startingCheckin, setStartingCheckin] = React.useState(false);
  const [selectedDetail, setSelectedDetail] =
    React.useState<CheckinSessionDetail | null>(null);

  // Phase 3: Conversational Voice Simulator state
  const [simLang, setSimLang] = React.useState<PreferredLanguage>("hi");
  const [simTurns, setSimTurns] = React.useState<ConversationTurn[]>([]);
  const [simInput, setSimInput] = React.useState("");
  const [simState, setSimState] =
    React.useState<ConversationStepResponse | null>(null);
  const [simLoading, setSimLoading] = React.useState(false);
  const [simColdNight, setSimColdNight] = React.useState(false);

  const loadAll = React.useCallback(async () => {
    if (!token || !profileId) return;
    setLoading(true);
    setError(null);
    try {
      const [p, cRes, ch, sRes] = await Promise.all([
        getElderlyProfile(token, profileId),
        listEmergencyContacts(token, profileId),
        getCheckinSettings(token, profileId),
        listProfileCheckinSessions(token, profileId),
      ]);
      setProfile(p);
      setEditName(p.name);
      setEditLang(p.preferred_language);
      setSimLang(p.preferred_language);
      setEditTz(p.timezone);
      setEditLocation(p.location || "");
      setEditConsent(p.consent_status);

      setContacts(cRes.items);

      setCheckin(ch);
      setCheckinTimes(ch.preferred_times);
      setCheckinDays(ch.days_of_week);
      setCheckinLang(ch.language);
      setCheckinEnabled(ch.enabled);
      setMaxRetries(ch.max_retries ?? 2);
      setRetryDelaySeconds(ch.retry_delay_seconds ?? 300);
      setSessions(sRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load profile.");
    } finally {
      setLoading(false);
    }
  }, [token, profileId]);

  React.useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSavingProfile(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await updateElderlyProfile(token, profileId, {
        name: editName.trim(),
        preferred_language: editLang,
        timezone: editTz.trim(),
        location: editLocation.trim(),
        consent_status: editConsent,
      });
      setProfile(updated);
      setNotice("Elderly profile updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update profile.");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleToggleStatus = async () => {
    if (!token || !profile) return;
    setError(null);
    setNotice(null);
    try {
      const updated =
        profile.status === "active"
          ? await deactivateElderlyProfile(token, profileId)
          : await updateElderlyProfile(token, profileId, { status: "active" });
      setProfile(updated);
      setNotice(
        updated.status === "active"
          ? "Profile reactivated."
          : "Profile deactivated."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to change status.");
    }
  };

  const resetContactForm = () => {
    setEditingContactId(null);
    setContactName("");
    setContactPhone("");
    setContactRel("");
    setContactDesignation(contacts.length === 0 ? "primary" : "secondary");
    setContactConsent("granted");
    setContactActive(true);
  };

  const startEditContact = (c: EmergencyContact) => {
    setEditingContactId(c.contact_id);
    setContactName(c.name);
    setContactPhone(c.phone_number);
    setContactRel(c.relationship);
    setContactDesignation(c.designation);
    setContactConsent(c.consent_status);
    setContactActive(c.is_active);
  };

  const handleSaveContact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSavingContact(true);
    setError(null);
    setNotice(null);
    try {
      if (editingContactId) {
        await updateEmergencyContact(token, profileId, editingContactId, {
          name: contactName.trim(),
          phone_number: contactPhone.trim(),
          relationship: contactRel.trim(),
          designation: contactDesignation,
          consent_status: contactConsent,
          is_active: contactActive,
        });
        setNotice("Emergency contact updated.");
      } else {
        await addEmergencyContact(token, profileId, {
          name: contactName.trim(),
          phone_number: contactPhone.trim(),
          relationship: contactRel.trim(),
          priority: contacts.length + 1,
          designation: contactDesignation,
          consent_status: contactConsent,
          is_active: contactActive,
        });
        setNotice("Emergency contact added.");
      }
      const cRes = await listEmergencyContacts(token, profileId);
      setContacts(cRes.items);
      resetContactForm();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save contact.");
    } finally {
      setSavingContact(false);
    }
  };

  const handleMoveContact = async (index: number, direction: -1 | 1) => {
    if (!token) return;
    const target = index + direction;
    if (target < 0 || target >= contacts.length) return;
    const reordered = [...contacts];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(target, 0, moved);

    setError(null);
    try {
      const updated = await reorderEmergencyContacts(
        token,
        profileId,
        reordered.map((c) => c.contact_id)
      );
      setContacts(updated);
      setNotice("Emergency contact priority order updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reorder contacts.");
    }
  };

  const handleAddTime = () => {
    if (!newTimeInput || checkinTimes.includes(newTimeInput)) return;
    setCheckinTimes([...checkinTimes, newTimeInput].sort());
  };

  const handleRemoveTime = (t: string) => {
    setCheckinTimes(checkinTimes.filter((item) => item !== t));
  };

  const toggleDay = (day: DayOfWeek) => {
    setCheckinDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    );
  };

  const handleSaveCheckin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSavingCheckin(true);
    setError(null);
    setNotice(null);
    try {
      const saved = await upsertCheckinSettings(token, profileId, {
        preferred_times: checkinTimes,
        days_of_week: checkinDays,
        language: checkinLang,
        enabled: checkinEnabled,
        max_retries: maxRetries,
        retry_delay_seconds: retryDelaySeconds,
      });
      setCheckin(saved);
      setNotice("Check-in schedule saved.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save check-in settings."
      );
    } finally {
      setSavingCheckin(false);
    }
  };

  const refreshSessions = async () => {
    if (!token) return;
    const res = await listProfileCheckinSessions(token, profileId);
    setSessions(res.items);
  };

  const handleStartCheckin = async () => {
    if (!token) return;
    setStartingCheckin(true);
    setError(null);
    setNotice(null);
    try {
      const created = await startManualCheckin(token, profileId);
      setNotice(
        `Check-in initiated (${created.provider_call_id || created.session_id}). Awaiting voice provider callback.`
      );
      await refreshSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start check-in.");
    } finally {
      setStartingCheckin(false);
    }
  };

  const handleCancelSession = async (sessionId: string) => {
    if (!token) return;
    setError(null);
    try {
      await cancelCheckinSession(token, sessionId);
      setNotice("Check-in session cancelled.");
      await refreshSessions();
      if (selectedDetail?.session.session_id === sessionId) {
        setSelectedDetail(await getCheckinSessionDetail(token, sessionId));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to cancel session.");
    }
  };

  const handleSimulateCallback = async (
    sess: CheckinSession,
    callStatus: VoiceCallStatus,
    outcome?: CheckinOutcome
  ) => {
    if (!token) return;
    setError(null);
    try {
      await sendMockVoiceCallback({
        session_id: sess.session_id,
        provider_call_id: sess.provider_call_id || "mock-call",
        call_status: callStatus,
        outcome,
        transcript_summary:
          outcome === "SAFE"
            ? "Elder confirmed they are safe."
            : outcome === "NEEDS_ASSISTANCE"
            ? "Elder requested caregiver follow-up."
            : outcome === "EMERGENCY"
            ? "Urgent assistance requested during check-in."
            : undefined,
      });
      setNotice(`Recorded provider callback (${outcome || callStatus}).`);
      await refreshSessions();
      if (selectedDetail?.session.session_id === sess.session_id) {
        setSelectedDetail(await getCheckinSessionDetail(token, sess.session_id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Callback failed.");
    }
  };

  const handleViewHistory = async (sessionId: string) => {
    if (!token) return;
    try {
      const detail = await getCheckinSessionDetail(token, sessionId);
      setSelectedDetail(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load history.");
    }
  };

  const handleTriggerSos = async () => {
    if (!token) return;
    setError(null);
    setNotice(null);
    try {
      const inc = await triggerManualSos(
        token,
        profileId,
        `Manual SOS triggered from ${profile?.name || "profile"} portal`
      );
      setNotice(
        `Emergency SOS incident created (${inc.state}). View and acknowledge on the Dashboard.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to trigger SOS.");
    }
  };

  const handleStartSimConversation = async () => {
    if (!token) return;
    setSimLoading(true);
    setError(null);
    try {
      const res = await simulateProfileConversation(token, profileId, {
        language: simLang,
        turns: [],
        ...(simColdNight ? { scenario: "cold_night" as const } : {}),
      });
      setSimState(res);
      setSimTurns(res.turns);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to start conversation."
      );
    } finally {
      setSimLoading(false);
    }
  };

  const handleSendSimTurn = async (
    utterance?: string,
    dtmf?: string,
    finalize = false
  ) => {
    if (!token) return;
    setSimLoading(true);
    setError(null);
    try {
      const res = await simulateProfileConversation(token, profileId, {
        language: simLang,
        turns: simTurns,
        latest_user_utterance: utterance,
        dtmf_digit: dtmf,
        finalize,
      });
      setSimState(res);
      setSimTurns(res.turns);
      setSimInput("");
      if (res.should_end_call) {
        await refreshSessions();
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to advance conversation."
      );
    } finally {
      setSimLoading(false);
    }
  };

  return (
    <ProtectedRoute>
      <AppShell>
        <div className="space-y-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <Link
              href="/saathi/dashboard"
              className="inline-flex items-center gap-2 text-sm font-medium text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Back to Dashboard
            </Link>

            {profile && (
              <div className="flex items-center gap-2.5">
                {profile.is_demo && <Badge variant="warning">Demo Seed</Badge>}
                <Badge variant={profile.status === "active" ? "default" : "outline"}>
                  {profile.status === "active" ? "Active Profile" : "Inactive Profile"}
                </Badge>
                <Button variant="outline" size="sm" onClick={handleToggleStatus}>
                  {profile.status === "active" ? "Deactivate" : "Reactivate"}
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() => void handleTriggerSos()}
                >
                  Trigger SOS
                </Button>
              </div>
            )}
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-xl border border-bad-line bg-bad-fill px-4 py-3 text-sm text-bad-text"
            >
              {error}
            </div>
          )}

          {notice && (
            <div
              role="status"
              className="rounded-xl border border-ok-line bg-ok-fill px-4 py-3 text-sm font-medium text-ok-text"
            >
              {notice}
            </div>
          )}

          {loading || !profile ? (
            <Card>
              <CardContent className="py-10 text-center text-sm text-[var(--muted-foreground)]">
                Loading elderly profile...
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-8">
              {/* 1. Elderly Profile Details */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <UserCheck
                      className="h-5 w-5 text-[var(--accent)]"
                      aria-hidden="true"
                    />
                    Elderly Profile Details
                  </CardTitle>
                  <CardDescription>
                    Manage personal preferences, timezone, location, and explicit consent status.
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleSaveProfile} className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <label
                        htmlFor="p-name"
                        className="block text-sm font-semibold text-[var(--foreground)]"
                      >
                        Full name
                      </label>
                      <input
                        id="p-name"
                        type="text"
                        required
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                        className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm"
                      />
                    </div>

                    <div className="space-y-1.5">
                      <label
                        htmlFor="p-lang"
                        className="block text-sm font-semibold text-[var(--foreground)]"
                      >
                        Preferred language
                      </label>
                      <select
                        id="p-lang"
                        value={editLang}
                        onChange={(e) =>
                          setEditLang(e.target.value as PreferredLanguage)
                        }
                        className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm"
                      >
                        <option value="en">English</option>
                        <option value="hi">Hindi</option>
                      </select>
                    </div>

                    <div className="space-y-1.5">
                      <label
                        htmlFor="p-tz"
                        className="block text-sm font-semibold text-[var(--foreground)]"
                      >
                        Timezone
                      </label>
                      <input
                        id="p-tz"
                        type="text"
                        required
                        value={editTz}
                        onChange={(e) => setEditTz(e.target.value)}
                        className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm"
                      />
                    </div>

                    <div className="space-y-1.5">
                      <label
                        htmlFor="p-loc"
                        className="block text-sm font-semibold text-[var(--foreground)]"
                      >
                        Location (optional)
                      </label>
                      <input
                        id="p-loc"
                        type="text"
                        value={editLocation}
                        onChange={(e) => setEditLocation(e.target.value)}
                        className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm"
                      />
                    </div>

                    <div className="space-y-1.5 sm:col-span-2">
                      <label
                        htmlFor="p-consent"
                        className="block text-sm font-semibold text-[var(--foreground)]"
                      >
                        Consent status
                      </label>
                      <select
                        id="p-consent"
                        value={editConsent}
                        onChange={(e) =>
                          setEditConsent(e.target.value as ConsentStatus)
                        }
                        className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm"
                      >
                        <option value="granted">Granted</option>
                        <option value="pending">Pending</option>
                        <option value="revoked">Revoked</option>
                      </select>
                    </div>

                    <div className="flex justify-end sm:col-span-2">
                      <Button type="submit" disabled={savingProfile}>
                        {savingProfile ? "Saving..." : "Save Profile Changes"}
                      </Button>
                    </div>
                  </form>
                </CardContent>
              </Card>

              {/* 2. Emergency Contacts */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Phone className="h-5 w-5 text-[var(--accent)]" aria-hidden="true" />
                    Emergency Contacts
                  </CardTitle>
                  <CardDescription>
                    Add Indian mobile numbers (+91), manage primary/secondary designations, and reorder escalation priority.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-6">
                  {contacts.length === 0 ? (
                    <p className="text-sm text-[var(--muted-foreground)]">
                      No emergency contacts added yet.
                    </p>
                  ) : (
                    <ul className="space-y-3">
                      {contacts.map((c, idx) => (
                        <li
                          key={c.contact_id}
                          className="flex flex-col justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/40 p-4 sm:flex-row sm:items-center"
                        >
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-[var(--foreground)] text-xs font-bold text-white">
                                {c.priority}
                              </span>
                              <span className="font-semibold text-[var(--foreground)]">
                                {c.name}
                              </span>
                              <Badge
                                variant={
                                  c.designation === "primary" ? "default" : "navy"
                                }
                              >
                                {c.designation}
                              </Badge>
                              <Badge variant={c.is_active ? "outline" : "warning"}>
                                {c.is_active ? "Active" : "Inactive"}
                              </Badge>
                            </div>
                            <p className="text-xs text-[var(--muted-foreground)]">
                              {c.phone_number} · {c.relationship} · Consent:{" "}
                              {c.consent_status}
                            </p>
                          </div>

                          <div className="flex items-center gap-2">
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={idx === 0}
                              onClick={() => void handleMoveContact(idx, -1)}
                              aria-label={`Move ${c.name} up`}
                            >
                              <ArrowUp className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={idx === contacts.length - 1}
                              onClick={() => void handleMoveContact(idx, 1)}
                              aria-label={`Move ${c.name} down`}
                            >
                              <ArrowDown className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => startEditContact(c)}
                            >
                              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                              Edit
                            </Button>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}

                  {/* Add / Edit Contact Form */}
                  <form
                    onSubmit={handleSaveContact}
                    className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--background)] p-5"
                  >
                    <div className="flex items-center justify-between">
                      <h4 className="text-sm font-bold text-[var(--foreground)]">
                        {editingContactId
                          ? "Edit Emergency Contact"
                          : "Add Emergency Contact"}
                      </h4>
                      {editingContactId && (
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={resetContactForm}
                        >
                          Cancel edit
                        </Button>
                      )}
                    </div>

                    <div className="grid gap-4 sm:grid-cols-3">
                      <div className="space-y-1.5">
                        <label
                          htmlFor="c-name"
                          className="block text-xs font-semibold text-[var(--foreground)]"
                        >
                          Contact name
                        </label>
                        <input
                          id="c-name"
                          type="text"
                          required
                          value={contactName}
                          onChange={(e) => setContactName(e.target.value)}
                          placeholder="Rohan Sharma"
                          className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label
                          htmlFor="c-phone"
                          className="block text-xs font-semibold text-[var(--foreground)]"
                        >
                          Indian mobile (+91)
                        </label>
                        <input
                          id="c-phone"
                          type="tel"
                          required
                          value={contactPhone}
                          onChange={(e) => setContactPhone(e.target.value)}
                          placeholder="+919876543210"
                          className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label
                          htmlFor="c-rel"
                          className="block text-xs font-semibold text-[var(--foreground)]"
                        >
                          Relationship
                        </label>
                        <input
                          id="c-rel"
                          type="text"
                          required
                          value={contactRel}
                          onChange={(e) => setContactRel(e.target.value)}
                          placeholder="Son / Daughter / Neighbor"
                          className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label
                          htmlFor="c-desig"
                          className="block text-xs font-semibold text-[var(--foreground)]"
                        >
                          Designation
                        </label>
                        <select
                          id="c-desig"
                          value={contactDesignation}
                          onChange={(e) =>
                            setContactDesignation(
                              e.target.value as ContactDesignation
                            )
                          }
                          className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
                        >
                          <option value="primary">Primary</option>
                          <option value="secondary">Secondary</option>
                        </select>
                      </div>

                      <div className="space-y-1.5">
                        <label
                          htmlFor="c-consent"
                          className="block text-xs font-semibold text-[var(--foreground)]"
                        >
                          Contact consent
                        </label>
                        <select
                          id="c-consent"
                          value={contactConsent}
                          onChange={(e) =>
                            setContactConsent(e.target.value as ConsentStatus)
                          }
                          className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
                        >
                          <option value="granted">Granted</option>
                          <option value="pending">Pending</option>
                          <option value="revoked">Revoked</option>
                        </select>
                      </div>

                      <div className="flex items-end pb-2">
                        <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium">
                          <input
                            type="checkbox"
                            checked={contactActive}
                            onChange={(e) => setContactActive(e.target.checked)}
                            className="h-4 w-4 rounded accent-[var(--accent)]"
                          />
                          Active contact
                        </label>
                      </div>
                    </div>

                    <div className="flex justify-end">
                      <Button type="submit" size="sm" disabled={savingContact}>
                        <Plus className="h-4 w-4" aria-hidden="true" />
                        {savingContact
                          ? "Saving..."
                          : editingContactId
                          ? "Update Contact"
                          : "Add Contact"}
                      </Button>
                    </div>
                  </form>
                </CardContent>
              </Card>

              {/* 3. Check-in Settings */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Bell className="h-5 w-5 text-[var(--accent)]" aria-hidden="true" />
                    Check-in Preferences
                  </CardTitle>
                  <CardDescription>
                    Configure preferred check-in times, days of the week, and Hindi or English language.
                    {checkin && (
                      <span className="ml-1 text-xs">
                        Last updated {new Date(checkin.updated_at).toLocaleString()}.
                      </span>
                    )}
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleSaveCheckin} className="space-y-5">
                    <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 px-4 py-3">
                      <div className="flex items-center gap-2.5">
                        <ShieldCheck
                          className="h-5 w-5 text-[var(--accent)]"
                          aria-hidden="true"
                        />
                        <div>
                          <p className="text-sm font-semibold text-[var(--foreground)]">
                            Scheduled Check-ins
                          </p>
                          <p className="text-xs text-[var(--muted-foreground)]">
                            Enable or pause automated check-in scheduling for {profile.name}.
                          </p>
                        </div>
                      </div>
                      <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-semibold">
                        <input
                          type="checkbox"
                          checked={checkinEnabled}
                          onChange={(e) => setCheckinEnabled(e.target.checked)}
                          className="h-4 w-4 rounded accent-[var(--accent)]"
                        />
                        {checkinEnabled ? "Enabled" : "Disabled"}
                      </label>
                    </div>

                    <div className="grid gap-5 sm:grid-cols-2">
                      <div className="space-y-2">
                        <label
                          htmlFor="ch-lang"
                          className="block text-sm font-semibold text-[var(--foreground)]"
                        >
                          Check-in language
                        </label>
                        <select
                          id="ch-lang"
                          value={checkinLang}
                          onChange={(e) =>
                            setCheckinLang(e.target.value as PreferredLanguage)
                          }
                          className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm"
                        >
                          <option value="en">English</option>
                          <option value="hi">Hindi (हिन्दी)</option>
                        </select>
                      </div>

                      <div className="space-y-2">
                        <label
                          htmlFor="ch-time"
                          className="block text-sm font-semibold text-[var(--foreground)]"
                        >
                          Preferred check-in times (24h)
                        </label>
                        <div className="flex gap-2">
                          <input
                            id="ch-time"
                            type="time"
                            value={newTimeInput}
                            onChange={(e) => setNewTimeInput(e.target.value)}
                            className="h-11 flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
                          />
                          <Button
                            type="button"
                            variant="outline"
                            onClick={handleAddTime}
                          >
                            Add Time
                          </Button>
                        </div>
                        <div className="flex flex-wrap gap-2 pt-1">
                          {checkinTimes.map((t) => (
                            <span
                              key={t}
                              className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent-soft)] px-3 py-1 text-xs font-semibold text-[var(--accent-strong)]"
                            >
                              {t}
                              <button
                                type="button"
                                onClick={() => handleRemoveTime(t)}
                                className="ml-1 hover:text-bad-text"
                                aria-label={`Remove ${t}`}
                              >
                                ×
                              </button>
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>

                    <div className="space-y-2">
                      <span className="block text-sm font-semibold text-[var(--foreground)]">
                        Days of the week
                      </span>
                      <div className="flex flex-wrap gap-2">
                        {ALL_DAYS.map((d) => {
                          const active = checkinDays.includes(d.id);
                          return (
                            <button
                              key={d.id}
                              type="button"
                              onClick={() => toggleDay(d.id)}
                              className={`rounded-lg border px-3.5 py-2 font-mono text-xs font-bold transition-colors focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-sky ${
                                active
                                  ? "border-[var(--accent)] bg-[var(--accent)] text-white"
                                  : "border-[var(--border)] bg-[var(--surface)] text-[var(--muted-foreground)] hover:bg-[var(--surface-muted)]"
                              }`}
                            >
                              {d.label}
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    <div className="grid gap-5 sm:grid-cols-2">
                      <div className="space-y-1.5">
                        <label
                          htmlFor="ch-retries"
                          className="block text-sm font-semibold text-[var(--foreground)]"
                        >
                          Max retry attempts (0–5)
                        </label>
                        <input
                          id="ch-retries"
                          type="number"
                          min={0}
                          max={5}
                          value={maxRetries}
                          onChange={(e) => setMaxRetries(Number(e.target.value))}
                          className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm"
                        />
                      </div>

                      <div className="space-y-1.5">
                        <label
                          htmlFor="ch-delay"
                          className="block text-sm font-semibold text-[var(--foreground)]"
                        >
                          Retry delay (seconds)
                        </label>
                        <input
                          id="ch-delay"
                          type="number"
                          min={30}
                          max={3600}
                          value={retryDelaySeconds}
                          onChange={(e) =>
                            setRetryDelaySeconds(Number(e.target.value))
                          }
                          className="h-11 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3.5 text-sm"
                        />
                      </div>
                    </div>

                    <div className="flex justify-end">
                      <Button type="submit" disabled={savingCheckin}>
                        {savingCheckin ? "Saving..." : "Save Check-in Settings"}
                      </Button>
                    </div>
                  </form>
                </CardContent>
              </Card>

              {/* 4. Check-in Operations & Step Functions History */}
              <Card>
                <CardHeader className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                  <div>
                    <CardTitle>Check-in Operations &amp; Execution History</CardTitle>
                    <CardDescription>
                      Manually trigger a check-in, inspect Step Functions history, or cancel an active run (times in Asia/Kolkata).
                    </CardDescription>
                  </div>
                  <Button
                    type="button"
                    onClick={handleStartCheckin}
                    disabled={startingCheckin}
                  >
                    {startingCheckin ? "Starting..." : "Start Check-in"}
                  </Button>
                </CardHeader>
                <CardContent className="space-y-5">
                  {sessions.length === 0 ? (
                    <p className="text-sm text-[var(--muted-foreground)]">
                      No check-in sessions recorded for {profile.name} yet.
                    </p>
                  ) : (
                    <ul className="space-y-3">
                      {sessions.map((sess) => {
                        const isActive = [
                          "PENDING",
                          "CALL_INITIATED",
                          "AWAITING_CALLBACK",
                          "RETRY_SCHEDULED",
                        ].includes(sess.status);
                        return (
                          <li
                            key={sess.session_id}
                            className="space-y-3 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/35 p-4"
                          >
                            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                              <div className="space-y-1">
                                <div className="flex flex-wrap items-center gap-2">
                                  <Badge variant="outline">{sess.trigger_type}</Badge>
                                  <Badge variant="navy">{sess.status}</Badge>
                                  {sess.outcome && (
                                    <Badge
                                      variant={
                                        sess.outcome === "SAFE" ? "success" : "warning"
                                      }
                                    >
                                      {sess.outcome}
                                    </Badge>
                                  )}
                                  <span className="text-xs text-[var(--muted-foreground)]">
                                    Attempt {sess.attempt}/{sess.max_retries + 1}
                                  </span>
                                </div>
                                <p className="text-xs text-[var(--muted-foreground)]">
                                  Started: {formatIST(sess.created_at)}
                                  {sess.provider_call_id
                                    ? ` · Call ID: ${sess.provider_call_id}`
                                    : ""}
                                </p>
                              </div>

                              <div className="flex flex-wrap items-center gap-2">
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => void handleViewHistory(sess.session_id)}
                                >
                                  Execution History
                                </Button>
                                {isActive && (
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => void handleCancelSession(sess.session_id)}
                                  >
                                    Cancel
                                  </Button>
                                )}
                              </div>
                            </div>

                            {isActive && sess.provider_name === "mock" && (
                              <div className="flex flex-wrap items-center gap-2 border-t border-[var(--border)] pt-3 text-xs">
                                <span className="font-semibold text-[var(--muted-foreground)]">
                                  MockVoiceProvider Callback:
                                </span>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() =>
                                    void handleSimulateCallback(sess, "COMPLETED", "SAFE")
                                  }
                                >
                                  SAFE
                                </Button>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() =>
                                    void handleSimulateCallback(
                                      sess,
                                      "COMPLETED",
                                      "NEEDS_ASSISTANCE"
                                    )
                                  }
                                >
                                  NEEDS_ASSISTANCE
                                </Button>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() =>
                                    void handleSimulateCallback(
                                      sess,
                                      "COMPLETED",
                                      "EMERGENCY"
                                    )
                                  }
                                >
                                  EMERGENCY
                                </Button>
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() =>
                                    void handleSimulateCallback(sess, "NO_ANSWER")
                                  }
                                >
                                  NO_ANSWER
                                </Button>
                              </div>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  )}

                  {selectedDetail && (
                    <div className="space-y-3 rounded-xl border border-[var(--border)] bg-[var(--background)] p-4">
                      <div className="flex items-center justify-between">
                        <h4 className="text-sm font-bold text-[var(--foreground)]">
                          Workflow Execution History ({selectedDetail.session.session_id.slice(0, 8)}…)
                        </h4>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => setSelectedDetail(null)}
                        >
                          Close
                        </Button>
                      </div>
                      <ol className="space-y-2 text-xs">
                        {selectedDetail.history.map((ev) => (
                          <li
                            key={ev.event_id}
                            className="flex flex-col justify-between gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 sm:flex-row sm:items-center"
                          >
                            <div>
                              <span className="font-semibold text-[var(--foreground)]">
                                {ev.state_name || ev.event_type}
                              </span>
                              {ev.detail && (
                                <p className="text-[var(--muted-foreground)]">
                                  {ev.detail}
                                </p>
                              )}
                            </div>
                            <span className="font-mono text-[11px] text-[var(--muted-foreground)]">
                              {formatIST(ev.timestamp)}
                            </span>
                          </li>
                        ))}
                      </ol>
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* 5. Phase 3: Conversational Voice Check-in Simulator */}
              <Card>
                <CardHeader className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                  <div>
                    <CardTitle>
                      Conversational Voice Check-in Simulator (Hindi / English)
                    </CardTitle>
                    <CardDescription>
                      Test multi-turn voice conversations, explicit SOS (DTMF 9), and Bedrock Nova intent extraction. Raw audio is never stored.
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    <select
                      aria-label="Conversation language"
                      value={simLang}
                      onChange={(e) =>
                        setSimLang(e.target.value as PreferredLanguage)
                      }
                      className="h-9 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-xs font-semibold"
                    >
                      <option value="hi">Hindi</option>
                      <option value="en">English</option>
                    </select>
                    <label className="flex items-center gap-1 text-xs font-semibold">
                      <input
                        type="checkbox"
                        checked={simColdNight}
                        onChange={(e) => setSimColdNight(e.target.checked)}
                      />
                      Cold night (demo)
                    </label>
                    <Button
                      type="button"
                      size="sm"
                      onClick={handleStartSimConversation}
                      disabled={simLoading}
                    >
                      {simTurns.length ? "Restart simulated check-in" : "Simulate check-in"}
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {token && (
                    <VoiceCheckin
                      token={token}
                      profileId={profileId}
                      elderName={profile?.name ?? "Elder"}
                      language={simLang}
                      coldNight={simColdNight}
                      onFinished={() => void refreshSessions()}
                    />
                  )}
                  {simTurns.length > 0 && (
                    <div className="space-y-3 rounded-xl border border-[var(--border)] bg-[var(--background)] p-4">
                      <ul className="space-y-2.5 text-sm">
                        {simTurns.map((t, i) => (
                          <li
                            key={i}
                            className={`rounded-xl px-4 py-2.5 ${
                              t.speaker === "assistant"
                                ? "bg-[var(--accent-soft)] text-[var(--accent-strong)]"
                                : "border border-[var(--border)] bg-[var(--surface)] text-[var(--foreground)]"
                            }`}
                          >
                            <span className="block text-[11px] font-bold uppercase tracking-wider opacity-75">
                              {t.speaker === "assistant" ? "Saathi AI" : profile.name}
                            </span>
                            <span>{t.text}</span>
                          </li>
                        ))}
                      </ul>

                      {!simState?.should_end_call && (
                        <div className="flex flex-wrap items-center gap-2 pt-2">
                          <input
                            type="text"
                            value={simInput}
                            onChange={(e) => setSimInput(e.target.value)}
                            placeholder={
                              simLang === "hi"
                                ? "Type elder reply (e.g. 'Haan main theek hoon')"
                                : "Type elder reply (e.g. 'Yes, I am doing well')"
                            }
                            className="h-10 flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
                          />
                          <Button
                            type="button"
                            size="sm"
                            disabled={simLoading || !simInput.trim()}
                            onClick={() =>
                              void handleSendSimTurn(simInput.trim(), undefined, false)
                            }
                          >
                            Send Reply
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={simLoading}
                            onClick={() =>
                              void handleSendSimTurn("SOS", "9", true)
                            }
                          >
                            Trigger SOS (9)
                          </Button>
                          <div className="flex w-full flex-wrap gap-2">
                            {SAMPLE_REPLIES[simLang].map((sample) => (
                              <Button
                                key={sample}
                                type="button"
                                size="sm"
                                variant="outline"
                                disabled={simLoading}
                                onClick={() => void handleSendSimTurn(sample, undefined, false)}
                              >
                                {sample}
                              </Button>
                            ))}
                          </div>
                        </div>
                      )}

                      {simState?.analysis && (
                        <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 text-xs">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-bold text-[var(--foreground)]">
                              AI Structured Analysis
                            </span>
                            <Badge>{simState.analysis.intent}</Badge>
                            <Badge variant="navy">
                              Confidence: {Math.round(simState.analysis.confidence * 100)}%
                            </Badge>
                            <Badge variant="outline">
                              {simState.analysis_source}
                            </Badge>
                          </div>
                          <p className="text-[var(--muted-foreground)]">
                            {simState.analysis.conversation_summary}
                          </p>
                          <p className="font-medium text-[var(--foreground)]">
                            Next step: {simState.analysis.recommended_next_step}
                          </p>
                        </div>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      </AppShell>
    </ProtectedRoute>
  );
}
