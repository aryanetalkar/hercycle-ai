import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { MessageSquarePlus, Send, Trash2 } from "lucide-react";
import {
  createChatSessionRequest,
  deleteChatSessionRequest,
  listChatMessagesRequest,
  listChatSessionsRequest,
  sendChatMessageRequest,
} from "../api/chat";
import MessageBubble from "../components/chat/MessageBubble";
import { Button, Card, EmptyState, ErrorState, Spinner, Toast } from "../components/ui";

export default function Luna() {
  const [sessions, setSessions] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [categoriesByMsg, setCategoriesByMsg] = useState({});
  const [paidTier, setPaidTier] = useState(true);

  const [loadingSessions, setLoadingSessions] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const sendingRef = useRef(false);
  const [sendError, setSendError] = useState("");

  const loadSessions = useCallback(async () => {
    setLoadingSessions(true);
    try {
      const data = await listChatSessionsRequest();
      const list = data.items || [];
      setSessions(list);
      setPaidTier(Boolean(data.gemini_paid_tier));
      if (list.length > 0 && !activeId) {
        setActiveId(list[0].id);
      }
    } catch {
      setSendError("Could not load chat sessions.");
    } finally {
      setLoadingSessions(false);
    }
  }, [activeId]);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const loadMessages = useCallback(async (sid) => {
    if (!sid) {
      setMessages([]);
      return;
    }
    setLoadingMessages(true);
    try {
      const data = await listChatMessagesRequest(sid);
      setMessages(data.items || []);
    } catch {
      setSendError("Could not load messages.");
    } finally {
      setLoadingMessages(false);
    }
  }, []);

  useEffect(() => {
    loadMessages(activeId);
  }, [activeId, loadMessages]);

  async function handleNewSession() {
    setSendError("");
    try {
      const data = await createChatSessionRequest("New Chat");
      const created = data.session;
      setSessions((prev) => [created, ...prev]);
      setActiveId(created.id);
      setMessages([]);
    } catch {
      setSendError("Could not start a new chat session.");
    }
  }

  async function handleDeleteSession(id) {
    try {
      await deleteChatSessionRequest(id);
      const remaining = sessions.filter((s) => s.id !== id);
      setSessions(remaining);
      if (activeId === id) {
        setActiveId(remaining[0]?.id || null);
      }
    } catch {
      setSendError("Could not delete chat session.");
    }
  }

  async function handleSend(e) {
    e?.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || sending || sendingRef.current) return;

    sendingRef.current = true;
    setSendError("");
    setSending(true);
    try {
      let targetId = activeId;
      if (!targetId) {
        const created = (await createChatSessionRequest(trimmed.slice(0, 80))).session;
        setSessions((prev) => [created, ...prev]);
        setActiveId(created.id);
        targetId = created.id;
      }

      const res = await sendChatMessageRequest(targetId, trimmed);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      if (res.personal_categories?.length) {
        setCategoriesByMsg((prev) => ({
          ...prev,
          [res.assistant_message.id]: res.personal_categories,
        }));
      }
      setQuestion("");
    } catch (err) {
      // Keep the typed question in the input box so the user can retry.
      const isTimeout =
        err.code === "ECONNABORTED" ||
        String(err.message || "").toLowerCase().includes("timeout");
      setSendError(
        err.response?.data?.error?.message ||
          (isTimeout
            ? "Luna took too long to respond (request timed out). Your question is preserved—please click Retry."
            : "Could not reach Luna AI. Your question is preserved—please retry.")
      );
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      {!paidTier && (
        <Toast
          tone="info"
          message="Demo mode: use fictional data only. Questions sent to Luna AI are processed by Google's Gemini API even when record personalization is off."
        />
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-ink sm:text-3xl">Luna AI</h1>
          <p className="text-sm text-muted">
            Educational answers grounded in vetted medical PDFs.{" "}
            <Link to="/settings" className="text-primary hover:underline">
              Manage AI consent →
            </Link>
          </p>
        </div>
        <Button size="sm" onClick={handleNewSession}>
          <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
          New Chat
        </Button>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Session sidebar */}
        <Card padding="p-3" className="space-y-2 lg:col-span-4 h-fit">
          <h2 className="px-2 text-xs font-semibold uppercase tracking-wider text-muted">
            Conversations
          </h2>
          {loadingSessions ? (
            <Spinner label="Loading chats…" />
          ) : sessions.length === 0 ? (
            <p className="px-2 py-3 text-xs text-muted">
              No conversations yet. Ask a question to begin.
            </p>
          ) : (
            <ul className="space-y-1">
              {sessions.map((s) => (
                <li
                  key={s.id}
                  className={`flex items-center justify-between gap-2 rounded-xl px-3 py-2 text-sm ${
                    s.id === activeId
                      ? "bg-lavender-light font-medium text-primary"
                      : "text-ink hover:bg-cream"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setActiveId(s.id)}
                    className="flex-1 truncate text-left cursor-pointer"
                  >
                    {s.title}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteSession(s.id)}
                    aria-label="Delete conversation"
                    className="rounded p-1 text-muted hover:text-error cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* Chat pane */}
        <Card className="flex flex-col justify-between gap-4 lg:col-span-8 min-h-[420px]">
          <div className="space-y-4 overflow-y-auto max-h-[55vh] pr-1">
            {loadingMessages ? (
              <Spinner label="Loading messages…" />
            ) : messages.length === 0 ? (
              <EmptyState
                title="Ask Luna a menstrual health question"
                description="Answers cite trusted documents. If AI consent is enabled in Settings, Luna can also summarize your recent cycle and symptom patterns."
              />
            ) : (
              messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  personalCategories={categoriesByMsg[msg.id] || []}
                />
              ))
            )}
            {sending && (
              <div className="pt-2">
                <Spinner label="Luna is reviewing trusted sources and preparing your answer (this can take up to a minute)…" />
              </div>
            )}
          </div>

          <div className="space-y-3 border-t border-lavender-light pt-3">
            {sendError && (
              <ErrorState
                title="Message could not be sent"
                message={sendError}
                onRetry={handleSend}
                retryLabel="Retry"
              />
            )}

            <form onSubmit={handleSend} className="flex gap-2">
              <label htmlFor="luna-question" className="sr-only">
                Ask Luna AI
              </label>
              <input
                id="luna-question"
                type="text"
                maxLength={1000}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask about cycle phases, cramps, PCOS, or your logged patterns…"
                className="flex-1 rounded-xl border border-lavender/60 bg-cream px-3.5 py-2.5 text-sm text-ink placeholder:text-muted/70"
              />
              <Button type="submit" loading={sending} disabled={sending || !question.trim()}>
                <Send className="h-4 w-4" aria-hidden="true" />
                <span className="sr-only sm:not-sr-only">Send</span>
              </Button>
            </form>

            <p className="text-[11px] text-muted">
              Educational tool only — no diagnosis, prescriptions, or fertility
              predictions. In an emergency, call 112.
            </p>
          </div>
        </Card>
      </div>
    </div>
  );
}
