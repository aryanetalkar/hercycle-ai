import { useCallback, useEffect, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";
import {
  createSymptomRequest,
  deleteSymptomRequest,
  listSymptomsRequest,
  updateSymptomRequest,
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
  Toast,
} from "../components/ui";

const SYMPTOM_CHIPS = [
  { value: "cramps", label: "Cramps" },
  { value: "headache", label: "Headache" },
  { value: "bloating", label: "Bloating" },
  { value: "acne", label: "Acne" },
  { value: "fatigue", label: "Fatigue" },
  { value: "breast_tenderness", label: "Breast tenderness" },
  { value: "custom", label: "Custom" },
];

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function Symptoms() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [filters, setFilters] = useState({ from: "", to: "" });
  const [status, setStatus] = useState("loading");
  const [toast, setToast] = useState(null);

  const [form, setForm] = useState({
    log_date: todayIso(),
    symptom_type: "cramps",
    custom_name: "",
    intensity: 3,
  });
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);

  const loadSymptoms = useCallback(async () => {
    setStatus("loading");
    try {
      const params = { page, per_page: 10 };
      if (filters.from) params.from = filters.from;
      if (filters.to) params.to = filters.to;
      const res = await listSymptomsRequest(params);
      setItems(res.items || []);
      setTotal(res.total || 0);
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, [page, filters]);

  useEffect(() => {
    loadSymptoms();
  }, [loadSymptoms]);

  async function handleCreate(e) {
    e.preventDefault();
    setToast(null);
    setSaving(true);
    try {
      await createSymptomRequest({
        ...form,
        intensity: Number(form.intensity),
      });
      setToast({ tone: "success", text: "Symptom logged." });
      setPage(1);
      await loadSymptoms();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not log symptom.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveEdit(e) {
    e.preventDefault();
    if (!editing) return;
    setToast(null);
    try {
      await updateSymptomRequest(editing.id, {
        log_date: editing.log_date,
        symptom_type: editing.symptom_type,
        custom_name: editing.custom_name || "",
        intensity: Number(editing.intensity),
      });
      setEditing(null);
      setToast({ tone: "success", text: "Symptom updated." });
      await loadSymptoms();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not update symptom.",
      });
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    try {
      await deleteSymptomRequest(deleting.id);
      setDeleting(null);
      setToast({ tone: "success", text: "Symptom deleted." });
      await loadSymptoms();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not delete symptom.",
      });
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink sm:text-3xl">
          Symptom Tracker
        </h1>
        <p className="mt-1 text-sm text-muted">
          Log daily physical symptoms and intensity (1–5).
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
        <h2 className="text-lg font-semibold text-ink">Quick Log</h2>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Symptom type">
          {SYMPTOM_CHIPS.map((chip) => (
            <button
              key={chip.value}
              type="button"
              onClick={() => setForm({ ...form, symptom_type: chip.value })}
              aria-pressed={form.symptom_type === chip.value}
              className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors cursor-pointer ${
                form.symptom_type === chip.value
                  ? "bg-primary text-white"
                  : "bg-lavender-light text-ink hover:bg-lavender/40"
              }`}
            >
              {chip.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Date"
            type="date"
            required
            value={form.log_date}
            onChange={(e) => setForm({ ...form, log_date: e.target.value })}
          />
          <div>
            <p className="block text-sm font-medium text-ink mb-1.5">
              Intensity (1 = mild, 5 = severe)
            </p>
            <div className="flex gap-2" role="group" aria-label="Intensity">
              {[1, 2, 3, 4, 5].map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  onClick={() => setForm({ ...form, intensity: lvl })}
                  aria-pressed={form.intensity === lvl}
                  className={`h-10 w-10 rounded-xl text-sm font-semibold border cursor-pointer ${
                    form.intensity === lvl
                      ? "bg-primary text-white border-primary"
                      : "bg-surface text-ink border-lavender/60 hover:bg-lavender-light"
                  }`}
                >
                  {lvl}
                </button>
              ))}
            </div>
          </div>

          {form.symptom_type === "custom" && (
            <div className="sm:col-span-2">
              <Input
                label="Custom symptom name"
                required
                value={form.custom_name}
                onChange={(e) =>
                  setForm({ ...form, custom_name: e.target.value })
                }
                placeholder="e.g., lower back ache"
              />
            </div>
          )}

          <div className="sm:col-span-2">
            <Button type="submit" loading={saving}>
              Log symptom
            </Button>
          </div>
        </form>
      </Card>

      {/* Date Filters */}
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

      {status === "loading" && <Spinner label="Loading symptoms…" />}
      {status === "error" && (
        <ErrorState
          title="Could not load symptoms"
          message="Please try again."
          onRetry={loadSymptoms}
        />
      )}

      {status === "success" && items.length === 0 && (
        <EmptyState
          title="No symptoms logged"
          description="Use the quick chips above to log how you feel today."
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
                <p className="font-semibold text-ink capitalize">
                  {item.symptom_type === "custom"
                    ? item.custom_name
                    : item.symptom_type.replace("_", " ")}
                </p>
                <p className="text-xs text-muted">
                  {item.log_date} • Intensity {item.intensity}/5
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label="Edit symptom"
                  onClick={() => setEditing({ ...item })}
                >
                  <Pencil className="h-4 w-4" aria-hidden="true" />
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label="Delete symptom"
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
        title="Edit Symptom"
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
              label="Symptom"
              options={SYMPTOM_CHIPS}
              value={editing.symptom_type}
              onChange={(e) =>
                setEditing({ ...editing, symptom_type: e.target.value })
              }
            />
            {editing.symptom_type === "custom" && (
              <Input
                label="Custom name"
                required
                value={editing.custom_name}
                onChange={(e) =>
                  setEditing({ ...editing, custom_name: e.target.value })
                }
              />
            )}
            <Input
              label="Intensity (1–5)"
              type="number"
              min={1}
              max={5}
              required
              value={editing.intensity}
              onChange={(e) =>
                setEditing({ ...editing, intensity: e.target.value })
              }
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
        title="Delete Symptom"
      >
        <div className="space-y-4">
          <p className="text-sm text-muted">
            Delete this symptom log from <strong>{deleting?.log_date}</strong>?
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
