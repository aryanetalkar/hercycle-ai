import { useCallback, useEffect, useState } from "react";
import { Bell, Check, Trash2 } from "lucide-react";
import {
  createReminderRequest,
  deleteReminderRequest,
  dismissReminderRequest,
  listRemindersRequest,
} from "../api/phase11";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  Select,
  Spinner,
  Toast,
} from "../components/ui";

const REPEAT_OPTIONS = [
  { value: "none", label: "Once" },
  { value: "daily", label: "Daily" },
  { value: "weekly", label: "Weekly" },
  { value: "monthly", label: "Monthly" },
];

export default function Reminders() {
  const [items, setItems] = useState([]);
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [status, setStatus] = useState("loading");
  const [toast, setToast] = useState(null);

  const [form, setForm] = useState({
    title: "",
    remind_at: "",
    repeat_rule: "none",
  });
  const [saving, setSaving] = useState(false);
  const [notifPerm, setNotifPerm] = useState(() =>
    typeof Notification !== "undefined" ? Notification.permission : "unsupported"
  );

  const loadReminders = useCallback(async () => {
    setStatus("loading");
    try {
      const data = await listRemindersRequest();
      setItems(data.items || []);
      setTimezone(data.timezone || "Asia/Kolkata");
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    loadReminders();
  }, [loadReminders]);

  async function handleEnableBrowserNotifications() {
    if (typeof Notification === "undefined") {
      setToast({ tone: "error", text: "Browser notifications are not supported here." });
      return;
    }
    const perm = await Notification.requestPermission();
    setNotifPerm(perm);
    if (perm === "granted") {
      new Notification("HerCycle AI", {
        body: "Generic reminder alerts enabled (no health details shown).",
      });
    } else {
      setToast({
        tone: "info",
        text: "Browser notifications were not enabled. In-app reminders still work while the app is open.",
      });
    }
  }

  async function handleCreate(e) {
    e.preventDefault();
    setToast(null);
    setSaving(true);
    try {
      await createReminderRequest({
        title: form.title.trim(),
        remind_at: form.remind_at,
        repeat_rule: form.repeat_rule,
      });
      setForm({ title: "", remind_at: "", repeat_rule: "none" });
      setToast({ tone: "success", text: "Reminder scheduled." });
      await loadReminders();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not create reminder.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleDismiss(id) {
    try {
      await dismissReminderRequest(id);
      await loadReminders();
    } catch {
      setToast({ tone: "error", text: "Could not dismiss reminder." });
    }
  }

  async function handleDelete(id) {
    try {
      await deleteReminderRequest(id);
      await loadReminders();
    } catch {
      setToast({ tone: "error", text: "Could not delete reminder." });
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink sm:text-3xl">Reminders</h1>
        <p className="mt-1 text-sm text-muted">
          Reminders are stored in UTC, displayed in your timezone ({timezone}),
          and appear only while the app is open.
        </p>
      </div>

      {toast && (
        <Toast
          tone={toast.tone}
          message={toast.text}
          onDismiss={() => setToast(null)}
        />
      )}

      <Card className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-0.5">
          <p className="text-sm font-semibold text-ink">
            Optional Browser Notifications
          </p>
          <p className="text-xs text-muted">
            Status: {notifPerm}. Uses generic wording with no health details.
          </p>
        </div>
        <Button
          size="sm"
          variant="secondary"
          onClick={handleEnableBrowserNotifications}
        >
          <Bell className="h-4 w-4" aria-hidden="true" />
          {notifPerm === "granted" ? "Test generic alert" : "Enable browser alerts"}
        </Button>
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold text-ink">Create Reminder</h2>
        <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Title"
            required
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="e.g., Log evening mood"
          />
          <Select
            label="Repeat"
            options={REPEAT_OPTIONS}
            value={form.repeat_rule}
            onChange={(e) => setForm({ ...form, repeat_rule: e.target.value })}
          />
          <div className="sm:col-span-2">
            <Input
              label={`Date & time (${timezone})`}
              type="datetime-local"
              required
              value={form.remind_at}
              onChange={(e) => setForm({ ...form, remind_at: e.target.value })}
            />
          </div>
          <div className="sm:col-span-2">
            <Button type="submit" loading={saving}>
              Save reminder
            </Button>
          </div>
        </form>
      </Card>

      {status === "loading" && <Spinner label="Loading reminders…" />}
      {status === "error" && (
        <ErrorState
          title="Could not load reminders"
          message="Please try again."
          onRetry={loadReminders}
        />
      )}

      {status === "success" && items.length === 0 && (
        <EmptyState
          title="No reminders yet"
          description="Create a custom reminder above, or enable period reminders in Privacy & Settings."
        />
      )}

      {status === "success" && items.length > 0 && (
        <div className="space-y-3">
          {items.map((item) => (
            <Card
              key={item.id}
              padding="p-4"
              className="flex flex-wrap items-center justify-between gap-3"
            >
              <div>
                <p className="font-semibold text-ink">{item.title}</p>
                <p className="text-xs text-muted">
                  {new Date(item.remind_at_local).toLocaleString()} • Repeat:{" "}
                  {item.repeat_rule} • {item.enabled ? "Active" : "Completed"}
                </p>
              </div>
              <div className="flex gap-2">
                {item.enabled && (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => handleDismiss(item.id)}
                    aria-label="Dismiss reminder"
                  >
                    <Check className="h-4 w-4" aria-hidden="true" />
                    Dismiss
                  </Button>
                )}
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => handleDelete(item.id)}
                  aria-label="Delete reminder"
                >
                  <Trash2 className="h-4 w-4 text-error" aria-hidden="true" />
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
