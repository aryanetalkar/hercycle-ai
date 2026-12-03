import { useEffect } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

const TONE_MAP = {
  info: {
    container: "bg-lavender-light border-lavender text-ink",
    Icon: Info,
    role: "status",
  },
  success: {
    container: "bg-success-bg border-success/30 text-success",
    Icon: CheckCircle2,
    role: "status",
  },
  error: {
    container: "bg-error-bg border-error/30 text-error",
    Icon: AlertCircle,
    role: "alert",
  },
};

export default function Toast({
  message,
  tone = "info",
  onDismiss,
  autoDismissMs = 0,
}) {
  useEffect(() => {
    if (!message || !autoDismissMs || !onDismiss) return;
    const timer = setTimeout(onDismiss, autoDismissMs);
    return () => clearTimeout(timer);
  }, [message, autoDismissMs, onDismiss]);

  if (!message) return null;

  const config = TONE_MAP[tone] || TONE_MAP.info;
  const { Icon } = config;

  return (
    <div
      role={config.role}
      className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm shadow-sm ${config.container}`}
    >
      <div className="flex items-center gap-2.5">
        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{message}</span>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="rounded-md p-1 opacity-75 hover:opacity-100 cursor-pointer"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
