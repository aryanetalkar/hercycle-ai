import { ExternalLink, ShieldAlert, UserCheck } from "lucide-react";

export default function MessageBubble({ message, personalCategories = [] }) {
  const isUser = message.role === "user";
  const isEmergency = message.status === "emergency";
  const sources = message.sources || [];

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl bg-primary px-4 py-3 text-sm text-white shadow-sm">
          <p className="whitespace-pre-wrap">{message.content}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex justify-start">
      <div
        className={`max-w-[90%] space-y-3 rounded-2xl border px-4 py-3.5 text-sm shadow-sm ${
          isEmergency
            ? "border-error/40 bg-error-bg text-ink"
            : "border-lavender-light bg-surface text-ink"
        }`}
      >
        {isEmergency && (
          <div className="flex items-center gap-2 font-semibold text-error">
            <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Urgent Medical Notice</span>
          </div>
        )}

        {message.used_personal_context && (
          <div className="inline-flex items-center gap-1.5 rounded-full bg-lavender-light px-2.5 py-0.5 text-xs font-medium text-primary">
            <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              Used your records
              {personalCategories.length > 0
                ? `: ${personalCategories.join(", ")}`
                : ""}
            </span>
          </div>
        )}

        {/* Plain-text rendering only — never raw HTML */}
        <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>

        {sources.length > 0 && (
          <div className="space-y-1.5 border-t border-lavender-light pt-2.5">
            <p className="text-xs font-semibold text-muted">Sources</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {sources.map((src) => (
                <div
                  key={`${src.label}-${src.page}`}
                  className="rounded-xl border border-lavender-light bg-cream p-2.5 text-xs"
                >
                  <p className="font-semibold text-ink">
                    [{src.label}] {src.title}
                  </p>
                  <p className="text-muted">
                    {src.publisher} • Page {src.page ?? "?"}
                  </p>
                  {src.source_url && (
                    <a
                      href={src.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-1 inline-flex items-center gap-1 text-primary hover:underline"
                    >
                      <span>Open source</span>
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </a>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
