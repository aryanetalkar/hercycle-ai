import { useCallback, useEffect, useState } from "react";
import {
  deleteMyRecordsRequest,
  exportMyDataRequest,
} from "../api/phase11";
import {
  getPreferencesRequest,
  updatePreferencesRequest,
} from "../api/users";
import { Button, Card, ErrorState, Input, Modal, Select, Spinner, Toast } from "../components/ui";

export default function Settings() {
  const [prefs, setPrefs] = useState(null);
  const [status, setStatus] = useState("loading");
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [selectedCategories, setSelectedCategories] = useState([]);
  const [deletingRecords, setDeletingRecords] = useState(false);

  const loadPrefs = useCallback(async () => {
    setStatus("loading");
    try {
      const data = await getPreferencesRequest();
      setPrefs(data.preferences);
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    loadPrefs();
  }, [loadPrefs]);

  async function handleSubmit(e) {
    e.preventDefault();
    setToast(null);
    setSaving(true);
    try {
      const data = await updatePreferencesRequest({
        language: prefs.language,
        timezone: prefs.timezone,
        period_reminders: prefs.period_reminders,
        reminder_days_before: Number(prefs.reminder_days_before),
        ai_consent: prefs.ai_consent,
        journal_ai_consent: prefs.journal_ai_consent,
      });
      setPrefs(data.preferences);
      setToast({ tone: "success", text: "Preferences saved." });
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not save preferences.",
      });
    } finally {
      setSaving(false);
    }
  }

  if (status === "loading") {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading preferences…" />
      </div>
    );
  }

  if (status === "error" || !prefs) {
    return (
      <div className="mx-auto max-w-2xl">
        <ErrorState
          title="Could not load preferences"
          message="Please try again."
          onRetry={loadPrefs}
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink sm:text-3xl">
          Privacy &amp; Settings
        </h1>
        <p className="mt-1 text-sm text-muted">
          Control your language, reminder timing, and AI personalization consent.
        </p>
      </div>

      {toast && (
        <Toast
          tone={toast.tone}
          message={toast.text}
          onDismiss={() => setToast(null)}
        />
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-ink">General</h2>
          <Select
            label="Language"
            value={prefs.language}
            onChange={(e) => setPrefs({ ...prefs, language: e.target.value })}
            options={[
              { value: "en", label: "English" },
              { value: "hi", label: "Hindi (coming soon)" },
              { value: "kn", label: "Kannada (coming soon)" },
            ]}
          />
          <Input
            label="Timezone"
            value={prefs.timezone}
            onChange={(e) => setPrefs({ ...prefs, timezone: e.target.value })}
          />
          <label className="flex items-center gap-2.5 text-sm text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={prefs.period_reminders}
              onChange={(e) =>
                setPrefs({ ...prefs, period_reminders: e.target.checked })
              }
              className="h-4 w-4 accent-primary"
            />
            <span>Enable period reminders</span>
          </label>
          <Input
            label="Reminder days before (0–14)"
            type="number"
            min={0}
            max={14}
            value={prefs.reminder_days_before}
            onChange={(e) =>
              setPrefs({ ...prefs, reminder_days_before: e.target.value })
            }
          />
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-ink">AI Consent</h2>
          <label className="flex items-start gap-2.5 text-sm text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={prefs.ai_consent}
              onChange={(e) =>
                setPrefs({ ...prefs, ai_consent: e.target.checked })
              }
              className="mt-1 h-4 w-4 accent-primary"
            />
            <span>
              Allow Luna AI to include a summary of my cycle, symptom, and mood
              records when answering my questions.
            </span>
          </label>
          <label className="flex items-start gap-2.5 text-sm text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={prefs.journal_ai_consent}
              onChange={(e) =>
                setPrefs({ ...prefs, journal_ai_consent: e.target.checked })
              }
              className="mt-1 h-4 w-4 accent-primary"
            />
            <span>
              Allow opted-in health journal entries to be included when relevant.
            </span>
          </label>
          {prefs.consent_updated_at && (
            <p className="text-xs text-muted">
              Consent last updated: {new Date(prefs.consent_updated_at).toLocaleString()}
            </p>
          )}
        </Card>

        <Button type="submit" loading={saving}>
          Save preferences
        </Button>
      </form>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold text-ink">Data Control</h2>
        <p className="text-sm text-muted">
          Download a JSON copy of your records or delete specific categories.
        </p>
        <div className="flex flex-wrap gap-3">
          <Button
            variant="secondary"
            onClick={async () => {
              try {
                const payload = await exportMyDataRequest();
                const blob = new Blob([JSON.stringify(payload, null, 2)], {
                  type: "application/json",
                });
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "hercycle-export.json";
                a.click();
                URL.revokeObjectURL(url);
                setToast({ tone: "success", text: "Data exported." });
              } catch {
                setToast({ tone: "error", text: "Could not export data." });
              }
            }}
          >
            Export my data (JSON)
          </Button>
          <Button variant="danger" onClick={() => setDeleteOpen(true)}>
            Delete selected records
          </Button>
        </div>
      </Card>

      <Modal
        isOpen={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Delete Records by Category"
      >
        <div className="space-y-4">
          <p className="text-sm text-muted">
            Choose which categories to permanently delete from your account:
          </p>
          <div className="space-y-2 text-sm">
            {[
              { id: "periods", label: "Periods" },
              { id: "symptoms", label: "Symptoms" },
              { id: "moods", label: "Moods" },
              { id: "journal", label: "Health Journal" },
              { id: "chats", label: "Luna AI Chats" },
            ].map((cat) => (
              <label key={cat.id} className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedCategories.includes(cat.id)}
                  onChange={(e) => {
                    setSelectedCategories((prev) =>
                      e.target.checked
                        ? [...prev, cat.id]
                        : prev.filter((c) => c !== cat.id)
                    );
                  }}
                  className="h-4 w-4 accent-primary"
                />
                <span>{cat.label}</span>
              </label>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={deletingRecords}
              disabled={!selectedCategories.length}
              onClick={async () => {
                setDeletingRecords(true);
                try {
                  await deleteMyRecordsRequest(selectedCategories);
                  setSelectedCategories([]);
                  setDeleteOpen(false);
                  setToast({ tone: "success", text: "Selected records deleted." });
                } catch {
                  setToast({ tone: "error", text: "Could not delete records." });
                } finally {
                  setDeletingRecords(false);
                }
              }}
            >
              Confirm Delete
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
