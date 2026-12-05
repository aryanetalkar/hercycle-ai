import { useCallback, useEffect, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";
import {
  createMoodRequest,
  deleteMoodRequest,
  listMoodsRequest,
  updateMoodRequest,
} from "../api/tracking";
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

const MOOD_CHIPS = [
  { value: "happy", label: "Happy" },
  { value: "sad", label: "Sad" },
  { value: "stressed", label: "Stressed" },
  { value: "anxious", label: "Anxious" },
  { value: "tired", label: "Tired" },
  { value: "irritated", label: "Irritated" },
];

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function Mood() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [filters, setFilters] = useState({ from: "", to: "" });
  const [status, setStatus] = useState("loading");
  const [toast, setToast] = useState(null);

  const [form, setForm] = useState({
    log_date: todayIso(),
    mood: "happy",
    note: "",
  });
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);

  const loadMoods = useCallback(async () => {
    setStatus("loading");
    try {
      const params = { page, per_page: 10 };
      if (filters.from) params.from = filters.from;
      if (filters.to) params.to = filters.to;
      const res = await listMoodsRequest(params);
      setItems(res.items || []);
      setTotal(res.total || 0);
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, [page, filters]);

  useEffect(() => {
    loadMoods();
  }, [loadMoods]);

  async function handleCreate(e) {
    e.preventDefault();
    setToast(null);
    setSaving(true);
    try {
      await createMoodRequest({
        log_date: form.log_date,
        mood: form.mood,
        note: form.note.trim() || null,
      });
      setForm({ ...form, note: "" });
      setToast({ tone: "success", text: "Mood logged." });
      setPage(1);
      await loadMoods();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not log mood.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveEdit(e) {
    e.preventDefault();
    if (!editing) return;
    try {
      await updateMoodRequest(editing.id, {
        log_date: editing.log_date,
        mood: editing.mood,
        note: editing.note?.trim() || null,
      });
      setEditing(null);
      setToast({ tone: "success", text: "Mood updated." });
      await loadMoods();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not update mood.",
      });
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    try {
      await deleteMoodRequest(deleting.id);
      setDeleting(null);
      setToast({ tone: "success", text: "Mood deleted." });
      await loadMoods();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not delete mood.",
      });
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink sm:text-3xl">
          Mood Tracker
        </h1>
        <p className="mt-1 text-sm text-muted">
          Track emotional patterns across your cycle.
        </p>
      </div>

      {toast && (
        <Toast
          tone={toast.tone}
          message={toast.text}
          onDismiss={() => setToast(null)}
        />
      )}

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold text-ink">How are you feeling?</h2>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Mood">
          {MOOD_CHIPS.map((chip) => (
            <button
              key={chip.value}
              type="button"
              onClick={() => setForm({ ...form, mood: chip.value })}
              aria-pressed={form.mood === chip.value}
              className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors cursor-pointer ${
                form.mood === chip.value
                  ? "bg-primary text-white"
                  : "bg-lavender-light text-ink hover:bg-lavender/40"
              }`}
            >
              {chip.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleCreate} className="space-y-4">
          <Input
            label="Date"
            type="date"
            required
            value={form.log_date}
            onChange={(e) => setForm({ ...form, log_date: e.target.value })}
          />
          <Textarea
            label="Note (optional)"
            rows={2}
            value={form.note}
            onChange={(e) => setForm({ ...form, note: e.target.value })}
          />
          <Button type="submit" loading={saving}>
            Log mood
          </Button>
        </form>
      </Card>

      <Card padding="p-4" className="grid gap-3 sm:grid-cols-3 items-end">
        <Input
          label="From"
          type="date"
          value={filters.from}
          onChange={(e) => {
            setPage(1);
            setFilters({ ...filters, from: e.target.value });
          }}
        />
        <Input
          label="To"
          type="date"
          value={filters.to}
          onChange={(e) => {
            setPage(1);
            setFilters({ ...filters, to: e.target.value });
          }}
        />
        <Button
          variant="ghost"
          onClick={() => {
            setPage(1);
            setFilters({ from: "", to: "" });
          }}
        >
          Clear filters
        </Button>
      </Card>

      {status === "loading" && <Spinner label="Loading moods…" />}
      {status === "error" && (
        <ErrorState
          title="Could not load moods"
          message="Please try again."
          onRetry={loadMoods}
        />
      )}

      {status === "success" && items.length === 0 && (
        <EmptyState
          title="No moods logged yet"
          description="Select a mood chip above to record today's mood."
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
                <p className="font-semibold text-ink capitalize">{item.mood}</p>
                <p className="text-xs text-muted">{item.log_date}</p>
                {item.note && <p className="mt-1 text-sm text-ink">{item.note}</p>}
              </div>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label="Edit mood"
                  onClick={() => setEditing({ ...item, note: item.note || "" })}
                >
                  <Pencil className="h-4 w-4" aria-hidden="true" />
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label="Delete mood"
                  onClick={() => setDeleting(item)}
                >
                  <Trash2 className="h-4 w-4 text-error" aria-hidden="true" />
                </Button>
              </div>
            </Card>
          ))}

          <div className="flex items-center justify-between pt-2 text-sm text-muted">
            <span>Total: {total}</span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
              >
                Previous
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={page * 10 >= total}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </div>
      )}

      <Modal
        isOpen={Boolean(editing)}
        onClose={() => setEditing(null)}
        title="Edit Mood"
      >
        {editing && (
          <form onSubmit={handleSaveEdit} className="space-y-4">
            <Input
              label="Date"
              type="date"
              required
              value={editing.log_date}
              onChange={(e) =>
                setEditing({ ...editing, log_date: e.target.value })
              }
            />
            <Select
              label="Mood"
              options={MOOD_CHIPS}
              value={editing.mood}
              onChange={(e) => setEditing({ ...editing, mood: e.target.value })}
            />
            <Textarea
              label="Note"
              rows={2}
              value={editing.note}
              onChange={(e) => setEditing({ ...editing, note: e.target.value })}
            />
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setEditing(null)}>
                Cancel
              </Button>
              <Button type="submit">Save</Button>
            </div>
          </form>
        )}
      </Modal>

      <Modal
        isOpen={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        title="Delete Mood"
      >
        <div className="space-y-4">
          <p className="text-sm text-muted">
            Delete this mood log from <strong>{deleting?.log_date}</strong>?
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDeleting(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={handleDelete}>
              Delete
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
