import { useCallback, useEffect, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";
import {
  createPeriodRequest,
  deletePeriodRequest,
  getPeriodPredictionRequest,
  getPeriodStatsRequest,
  listPeriodsRequest,
  updatePeriodRequest,
} from "../api/periods";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  Select,
  Spinner,
  Textarea,
  Toast,
} from "../components/ui";

const FLOW_OPTIONS = [
  { value: "", label: "Not specified" },
  { value: "light", label: "Light" },
  { value: "medium", label: "Medium" },
  { value: "heavy", label: "Heavy" },
];

export default function Periods() {
  const [periods, setPeriods] = useState([]);
  const [stats, setStats] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [status, setStatus] = useState("loading");
  const [toast, setToast] = useState(null);

  const [form, setForm] = useState({
    start_date: "",
    end_date: "",
    flow: "",
    notes: "",
  });
  const [saving, setSaving] = useState(false);

  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);

  const loadAll = useCallback(async () => {
    setStatus("loading");
    try {
      const [listRes, statsRes, predRes] = await Promise.all([
        listPeriodsRequest({ per_page: 50 }),
        getPeriodStatsRequest(),
        getPeriodPredictionRequest(),
      ]);
      setPeriods(listRes.items || []);
      setStats(statsRes);
      setPrediction(predRes);
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleCreate(e) {
    e.preventDefault();
    setToast(null);
    setSaving(true);
    try {
      await createPeriodRequest({
        start_date: form.start_date,
        end_date: form.end_date || null,
        flow: form.flow || null,
        notes: form.notes.trim() || null,
      });
      setForm({ start_date: "", end_date: "", flow: "", notes: "" });
      setToast({ tone: "success", text: "Period recorded." });
      await loadAll();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not save period.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleFinishToday(period) {
    const todayIso = new Date().toISOString().slice(0, 10);
    setToast(null);
    try {
      await updatePeriodRequest(period.id, { end_date: todayIso });
      setToast({ tone: "success", text: "Ongoing period marked finished." });
      await loadAll();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not finish period.",
      });
    }
  }

  async function handleSaveEdit(e) {
    e.preventDefault();
    if (!editing) return;
    setToast(null);
    try {
      await updatePeriodRequest(editing.id, {
        start_date: editing.start_date,
        end_date: editing.end_date || null,
        flow: editing.flow || null,
        notes: editing.notes?.trim() || null,
      });
      setEditing(null);
      setToast({ tone: "success", text: "Period updated." });
      await loadAll();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not update period.",
      });
    }
  }

  async function handleConfirmDelete() {
    if (!deleting) return;
    setToast(null);
    try {
      await deletePeriodRequest(deleting.id);
      setDeleting(null);
      setToast({ tone: "success", text: "Period deleted." });
      await loadAll();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not delete period.",
      });
    }
  }

  if (status === "loading") {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading period records…" />
      </div>
    );
  }

  if (status === "error") {
    return (
      <ErrorState
        title="Could not load periods"
        message="Please try again."
        onRetry={loadAll}
      />
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink sm:text-3xl">
          Period Tracker
        </h1>
        <p className="mt-1 text-sm text-muted">
          Log period dates, flow intensity, and view cycle estimates.
        </p>
      </div>

      {toast && (
        <Toast
          tone={toast.tone}
          message={toast.text}
          onDismiss={() => setToast(null)}
        />
      )}

      {/* Prediction & Stats Summary */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-xs font-medium text-muted">Current Cycle Day</p>
          <p className="mt-1 text-2xl font-semibold text-ink">
            {stats?.current_cycle_day ?? "—"}
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-muted">Average Cycle</p>
          <p className="mt-1 text-2xl font-semibold text-ink">
            {stats?.average_cycle_length
              ? `${stats.average_cycle_length} days`
              : "Not enough data"}
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-muted">Next Estimate</p>
          <p className="mt-1 text-base font-semibold text-ink">
            {prediction?.predicted_start || prediction?.message}
          </p>
          {prediction?.window_start && (
            <p className="text-xs text-muted">
              Window: {prediction.window_start} to {prediction.window_end}
            </p>
          )}
        </Card>
      </div>

      {prediction?.notes?.length > 0 && (
        <Toast tone="info" message={`Note: ${prediction.notes.join("; ")}.`} />
      )}

      <p className="text-xs text-muted">
        {prediction?.disclaimer ||
          "Estimate, not a guarantee. Do not use for contraception."}
      </p>

      {/* Add Period Form */}
      <Card className="space-y-4">
        <h2 className="text-lg font-semibold text-ink">Log a Period</h2>
        <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Start date"
            type="date"
            required
            value={form.start_date}
            onChange={(e) => setForm({ ...form, start_date: e.target.value })}
          />
          <Input
            label="End date (leave blank if ongoing)"
            type="date"
            value={form.end_date}
            onChange={(e) => setForm({ ...form, end_date: e.target.value })}
          />
          <Select
            label="Flow intensity"
            options={FLOW_OPTIONS}
            value={form.flow}
            onChange={(e) => setForm({ ...form, flow: e.target.value })}
          />
          <Textarea
            label="Notes (optional)"
            rows={2}
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
          />
          <div className="sm:col-span-2">
            <Button type="submit" loading={saving}>
              Save period
            </Button>
          </div>
        </form>
      </Card>

      {/* Recorded Periods List */}
      <div className="space-y-3">
        <h2 className="text-lg font-semibold text-ink">Recorded Periods</h2>
        {periods.length === 0 ? (
          <EmptyState
            title="No periods recorded yet"
            description="Use the form above to record your first period."
          />
        ) : (
          <div className="space-y-3">
            {periods.map((p) => (
              <Card
                key={p.id}
                padding="p-4"
                className="flex flex-wrap items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-ink">
                      {p.start_date} → {p.end_date || "Ongoing"}
                    </span>
                    {p.duration_days && (
                      <span className="rounded-full bg-lavender-light px-2.5 py-0.5 text-xs font-medium text-primary">
                        {p.duration_days} day(s)
                      </span>
                    )}
                    {p.flow && (
                      <span className="rounded-full bg-cream px-2.5 py-0.5 text-xs text-muted capitalize">
                        {p.flow} flow
                      </span>
                    )}
                  </div>
                  {p.notes && <p className="text-sm text-muted">{p.notes}</p>}
                </div>

                <div className="flex items-center gap-2">
                  {p.is_ongoing && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => handleFinishToday(p)}
                    >
                      Finish today
                    </Button>
                  )}
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label="Edit period"
                    onClick={() => setEditing({ ...p, flow: p.flow || "", end_date: p.end_date || "", notes: p.notes || "" })}
                  >
                    <Pencil className="h-4 w-4" aria-hidden="true" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label="Delete period"
                    onClick={() => setDeleting(p)}
                  >
                    <Trash2 className="h-4 w-4 text-error" aria-hidden="true" />
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Edit Modal */}
      <Modal
        isOpen={Boolean(editing)}
        onClose={() => setEditing(null)}
        title="Edit Period"
      >
        {editing && (
          <form onSubmit={handleSaveEdit} className="space-y-4">
            <Input
              label="Start date"
              type="date"
              required
              value={editing.start_date}
              onChange={(e) =>
                setEditing({ ...editing, start_date: e.target.value })
              }
            />
            <Input
              label="End date"
              type="date"
              value={editing.end_date}
              onChange={(e) =>
                setEditing({ ...editing, end_date: e.target.value })
              }
            />
            <Select
              label="Flow intensity"
              options={FLOW_OPTIONS}
              value={editing.flow}
              onChange={(e) => setEditing({ ...editing, flow: e.target.value })}
            />
            <Textarea
              label="Notes"
              rows={2}
              value={editing.notes}
              onChange={(e) => setEditing({ ...editing, notes: e.target.value })}
            />
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setEditing(null)}>
                Cancel
              </Button>
              <Button type="submit">Save changes</Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        title="Delete Period"
      >
        <div className="space-y-4">
          <p className="text-sm text-muted">
            Are you sure you want to delete the period starting{" "}
            <strong>{deleting?.start_date}</strong>?
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDeleting(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={handleConfirmDelete}>
              Delete
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
