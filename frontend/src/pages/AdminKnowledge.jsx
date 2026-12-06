import { useCallback, useEffect, useState } from "react";
import { FileText, RefreshCw, Search, Trash2, UploadCloud } from "lucide-react";
import {
  deleteDocumentRequest,
  listDocumentsRequest,
  reindexDocumentRequest,
  retrievalTestRequest,
  uploadDocumentRequest,
} from "../api/admin";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  Spinner,
  Toast,
} from "../components/ui";

export default function AdminKnowledge() {
  const [docs, setDocs] = useState([]);
  const [status, setStatus] = useState("loading");
  const [toast, setToast] = useState(null);
  const [previewChunks, setPreviewChunks] = useState([]);

  const [form, setForm] = useState({
    title: "",
    publisher: "",
    source_url: "",
    publication_year: "",
  });
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [reindexingId, setReindexingId] = useState(null);
  const [deleting, setDeleting] = useState(null);

  const [testQuestion, setTestQuestion] = useState("");
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);

  const loadDocs = useCallback(async () => {
    setStatus("loading");
    try {
      const data = await listDocumentsRequest();
      setDocs(data.items || []);
      setStatus("success");
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not load documents.",
      });
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  async function handleUpload(e) {
    e.preventDefault();
    if (!file) {
      setToast({ tone: "error", text: "Please select a PDF file." });
      return;
    }

    setToast(null);
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("title", form.title.trim());
      fd.append("publisher", form.publisher.trim());
      fd.append("source_url", form.source_url.trim());
      if (form.publication_year.trim()) {
        fd.append("publication_year", form.publication_year.trim());
      }
      fd.append("file", file);

      const res = await uploadDocumentRequest(fd);
      setPreviewChunks(res.chunks_preview || []);
      setForm({ title: "", publisher: "", source_url: "", publication_year: "" });
      setFile(null);
      setToast({
        tone: res.document?.status === "ready" ? "success" : "info",
        text: `PDF processed (status: ${res.document?.status}).`,
      });
      await loadDocs();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Upload failed.",
      });
    } finally {
      setUploading(false);
    }
  }

  async function handleReindex(docId) {
    setReindexingId(docId);
    setToast(null);
    try {
      const res = await reindexDocumentRequest(docId);
      setToast({
        tone: res.document?.status === "ready" ? "success" : "error",
        text:
          res.document?.status === "ready"
            ? "Document reindexed successfully."
            : res.document?.error_message || "Reindex failed.",
      });
      await loadDocs();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Reindex failed.",
      });
    } finally {
      setReindexingId(null);
    }
  }

  async function handleConfirmDelete() {
    if (!deleting) return;
    try {
      await deleteDocumentRequest(deleting.id);
      setDeleting(null);
      setToast({ tone: "success", text: "Document deleted." });
      await loadDocs();
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not delete document.",
      });
    }
  }

  async function handleRetrievalTest(e) {
    e.preventDefault();
    if (!testQuestion.trim()) return;
    setTesting(true);
    setToast(null);
    setTestResult(null);
    try {
      const res = await retrievalTestRequest(testQuestion.trim());
      setTestResult(res);
    } catch (err) {
      setToast({
        tone: "error",
        text: err.response?.data?.error?.message || "Retrieval test failed.",
      });
    } finally {
      setTesting(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-primary">
          Admin Only
        </p>
        <h1 className="mt-1 text-2xl font-semibold text-ink sm:text-3xl">
          Knowledge Base &amp; RAG Diagnostics
        </h1>
        <p className="mt-1 text-sm text-muted">
          Upload trusted medical PDFs (max 20 MB), manage ChromaDB indexing, and
          test cited retrieval.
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
        <div className="flex items-center gap-2 text-primary">
          <UploadCloud className="h-5 w-5" aria-hidden="true" />
          <h2 className="text-lg font-semibold text-ink">Upload Reference PDF</h2>
        </div>

        <form onSubmit={handleUpload} className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Document title"
            required
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="e.g., WHO PCOS Fact Sheet"
          />
          <Input
            label="Publisher"
            required
            value={form.publisher}
            onChange={(e) => setForm({ ...form, publisher: e.target.value })}
            placeholder="e.g., World Health Organization"
          />
          <Input
            label="Source URL"
            type="url"
            required
            value={form.source_url}
            onChange={(e) => setForm({ ...form, source_url: e.target.value })}
            placeholder="https://..."
          />
          <Input
            label="Publication year (optional)"
            type="number"
            min={1900}
            max={2100}
            value={form.publication_year}
            onChange={(e) =>
              setForm({ ...form, publication_year: e.target.value })
            }
          />
          <div className="sm:col-span-2 space-y-1.5">
            <label
              htmlFor="pdf-upload"
              className="block text-sm font-medium text-ink"
            >
              PDF file <span className="text-error">*</span>
            </label>
            <input
              id="pdf-upload"
              type="file"
              accept="application/pdf,.pdf"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="block w-full text-sm text-muted file:mr-4 file:rounded-xl file:border-0 file:bg-lavender-light file:px-4 file:py-2 file:text-sm file:font-medium file:text-primary hover:file:bg-lavender/40"
            />
          </div>
          <div className="sm:col-span-2">
            <Button type="submit" loading={uploading}>
              {uploading ? "Processing & Indexing…" : "Upload & Index PDF"}
            </Button>
          </div>
        </form>
      </Card>

      {previewChunks.length > 0 && (
        <Card className="space-y-3 border-lavender">
          <h2 className="text-lg font-semibold text-ink">
            Chunk Preview (First {previewChunks.length} Chunks)
          </h2>
          <div className="space-y-3">
            {previewChunks.map((chunk) => (
              <div
                key={`${chunk.page}-${chunk.chunk_index}`}
                className="rounded-xl border border-lavender-light bg-cream p-3 text-sm"
              >
                <p className="text-xs font-semibold text-primary">
                  Page {chunk.page} • Chunk {chunk.chunk_index + 1}
                </p>
                <p className="mt-1 whitespace-pre-wrap text-ink">{chunk.text}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Retrieval Test Tool */}
      <Card className="space-y-4">
        <div className="flex items-center gap-2 text-primary">
          <Search className="h-5 w-5" aria-hidden="true" />
          <h2 className="text-lg font-semibold text-ink">Retrieval &amp; Citation Test</h2>
        </div>
        <form onSubmit={handleRetrievalTest} className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <Input
              label="Test question"
              value={testQuestion}
              onChange={(e) => setTestQuestion(e.target.value)}
              placeholder="Ask a menstrual health question…"
            />
          </div>
          <Button type="submit" loading={testing}>
            Run Test
          </Button>
        </form>

        {testResult && (
          <div className="space-y-4 border-t border-lavender-light pt-4">
            <div>
              <span className="rounded-full bg-lavender-light px-2.5 py-0.5 text-xs font-medium text-primary">
                Status: {testResult.status}
              </span>
              <p className="mt-2 whitespace-pre-wrap text-sm text-ink">
                {testResult.answer}
              </p>
            </div>

            {testResult.sources?.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-ink">Verified Sources</h3>
                <ul className="space-y-1 text-xs text-muted">
                  {testResult.sources.map((src) => (
                    <li key={src.label}>
                      <strong>[{src.label}]</strong> {src.title} ({src.publisher}, p. {src.page})
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {testResult.retrieved?.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-ink">
                  Retrieved Chunks &amp; Cosine Distances
                </h3>
                <div className="space-y-2">
                  {testResult.retrieved.map((item, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl border border-lavender-light bg-cream p-3 text-xs"
                    >
                      <p className="font-semibold text-primary">
                        Distance: {Number(item.distance).toFixed(4)} •{" "}
                        {item.metadata?.title} (p. {item.metadata?.page})
                      </p>
                      <p className="mt-1 text-ink/90 line-clamp-3">{item.text}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Card>

      {status === "loading" && <Spinner label="Loading documents…" />}
      {status === "error" && (
        <ErrorState
          title="Could not load documents"
          message="Verify you are signed in as an admin."
          onRetry={loadDocs}
        />
      )}

      {status === "success" && docs.length === 0 && (
        <EmptyState
          icon={FileText}
          title="No documents uploaded yet"
          description="Upload a trusted medical PDF above to begin."
        />
      )}

      {status === "success" && docs.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold text-ink">Uploaded Documents</h2>
          {docs.map((doc) => (
            <Card
              key={doc.id}
              padding="p-4"
              className="flex flex-wrap items-center justify-between gap-3"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-ink">{doc.title}</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                      doc.status === "ready"
                        ? "bg-success-bg text-success"
                        : doc.status === "failed"
                        ? "bg-error-bg text-error"
                        : "bg-lavender-light text-primary"
                    }`}
                  >
                    {doc.status}
                  </span>
                </div>
                <p className="text-xs text-muted">
                  {doc.publisher} • {doc.page_count ?? 0} page(s) •{" "}
                  {doc.chunk_count ?? 0} chunk(s)
                </p>
                {doc.error_message && (
                  <p className="text-xs text-error">{doc.error_message}</p>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  loading={reindexingId === doc.id}
                  onClick={() => handleReindex(doc.id)}
                  aria-label="Reindex document"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Reindex
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label="Delete document"
                  onClick={() => setDeleting(doc)}
                >
                  <Trash2 className="h-4 w-4 text-error" aria-hidden="true" />
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        isOpen={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        title="Delete Document"
      >
        <div className="space-y-4">
          <p className="text-sm text-muted">
            Delete <strong>{deleting?.title}</strong>, its PDF file, and its
            ChromaDB vectors?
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
