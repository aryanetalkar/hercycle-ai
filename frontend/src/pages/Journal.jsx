import { useCallback, useEffect, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";
import {
  createJournalRequest,
  deleteJournalRequest,
  listJournalRequest,
  updateJournalRequest,
} from "../api/tracking";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  Spinner,
  Textarea,
  Toast,
} from "../components/ui";

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

export default function Journal() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [filters, setFilters] = useState({ from: "", to: "" });
  const [status, setStatus] = useState("loading");
  const [toast, setToast] = useState(null);

  const [form, setForm] = useState({
    entry_date: todayIso(),
    title: "",
    content: "",
    include_in_ai: false,
  });
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);

  const isDirty = Boolean(form.title.trim() || form.content.trim());

  useEffect(() => {
    function handleBeforeUnload(e) {
      if (isDirty) {
        e.preventDefault();
        e.returnValue = "";
      }
    }
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [isDirty]);

  const loadJournal = useCallback(async () => {
    setStatus("loading");
    try {
      const params = { page, per_page: 10 };
      if (filters.from) params.from = filters.from;
      if (filters.to) params.to = filters.to;
      const res = await listJournalRequest(params);
      setItems(res.items || []);
      setTotal(res.total || 0);
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, [page, filters]);

  useEffect(() => {
    loadJournal();
  }, [loadJournal]);

  async function handleCreate(e) {
    e.preventDefault();
    setToast(null);
    setSaving(true);
    try {
      await createJournalRequest(form);
      setForm({
        entry_date: todayIso(),
        title: "",
        content: "",
        include_in_ai: false,
      });
      setToast({ tone: "success", text: "Journal entry saved." });
      setPage(1);
      await loadJournal();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not save entry.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveEdit(e) {
    e.preventDefault();
    if (!editing) return;
    try {
      await updateJournalRequest(editing.id, {
        entry_date: editing.entry_date,
        title: editing.title,
        content: editing.content,
        include_in_ai: Boolean(editing.include_in_ai),
      });
      setEditing(null);
      setToast({ tone: "success", text: "Journal entry updated." });
      await loadJournal();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not update entry.",
      });
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    try {
      await deleteJournalRequest(deleting.id);
      setDeleting(null);
      setToast({ tone: "success", text: "Journal entry deleted." });
      await loadJournal();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not delete entry.",
      });
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink sm:text-3xl">
          Health Journal
        </h1>
        <p className="mt-1 text-sm text-muted">
          Record private notes, observations, and cycle experiences.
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
        <h2 className="text-lg font-semibold text-ink">New Entry</h2>
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Date"
              type="date"
              required
              value={form.entry_date}
              onChange={(e) => setForm({ ...form, entry_date: e.target.value })}
            />
            <Input
              label="Title"
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g., Energy and sleep notes"
            />
          </div>
          <Textarea
            label="Observation"
            rows={4}
            required
            value={form.content}
            onChange={(e) => setForm({ ...form, content: e.target.value })}
            placeholder="Write your private notes here…"
          />
          <label className="flex items-center gap-2.5 text-sm text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={form.include_in_ai}
              onChange={(e) =>
                setForm({ ...form, include_in_ai: e.target.checked })
              }
              className="h-4 w-4 accent-primary"
            />
            <span>Let Luna use this entry</span>
          </label>
          {isDirty && (
            <p className="text-xs text-muted">
              You have unsaved text in this form.
            </p>
          )}
          <Button type="submit" loading={saving}>
            Save entry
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

      {status === "loading" && <Spinner label="Loading journal…" />}
      {status === "error" && (
        <ErrorState
          title="Could not load journal"
          message="Please try again."
          onRetry={loadJournal}
        />
      )}

      {status === "success" && items.length === 0 && (
        <EmptyState
          title="No journal entries yet"
          description="Your private health notes will appear here."
        />
      )}

      {status === "success" && items.length > 0 && (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id} className="space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="text-lg font-semibold text-ink">
                    {item.title}
                  </h3>
                  <p className="text-xs text-muted">
                    {item.entry_date}
                    {item.include_in_ai ? " • Shared with Luna AI" : ""}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label="Edit entry"
                    onClick={() => setEditing({ ...item })}
                  >
                    <Pencil className="h-4 w-4" aria-hidden="true" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label="Delete entry"
                    onClick={() => setDeleting(item)}
                  >
                    <Trash2 className="h-4 w-4 text-error" aria-hidden="true" />
                  </Button>
                </div>
              </div>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink">
                {item.content}
              </p>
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
        title="Edit Journal Entry"
      >
        {editing && (
          <form onSubmit={handleSaveEdit} className="space-y-4">
            <Input
              label="Date"
              type="date"
              required
              value={editing.entry_date}
              onChange={(e) =>
                setEditing({ ...editing, entry_date: e.target.value })
              }
            />
            <Input
              label="Title"
              required
              value={editing.title}
              onChange={(e) =>
                setEditing({ ...editing, title: e.target.value })
              }
            />
            <Textarea
              label="Observation"
              rows={4}
              required
              value={editing.content}
              onChange={(e) =>
                setEditing({ ...editing, content: e.target.value })
              }
            />
            <label className="flex items-center gap-2.5 text-sm text-ink cursor-pointer">
              <input
                type="checkbox"
                checked={Boolean(editing.include_in_ai)}
                onChange={(e) =>
                  setEditing({ ...editing, include_in_ai: e.target.checked })
                }
                className="h-4 w-4 accent-primary"
              />
              <span>Let Luna use this entry</span>
            </label>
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
        title="Delete Journal Entry"
      >
        <div className="space-y-4">
          <p className="text-sm text-muted">
            Delete journal entry <strong>{deleting?.title}</strong>?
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
