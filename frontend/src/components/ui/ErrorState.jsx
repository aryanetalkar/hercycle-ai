import { AlertTriangle } from "lucide-react";
import Button from "./Button";

export default function ErrorState({
  title = "Something went wrong",
  message = "We could not complete your request. Please try again.",
  onRetry,
  retryLabel = "Try again",
}) {
  return (
    <div
      role="alert"
      className="rounded-2xl border border-error/25 bg-error-bg p-6 text-left"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle
          className="mt-0.5 h-5 w-5 shrink-0 text-error"
          aria-hidden="true"
        />
        <div className="space-y-1.5">
          <h3 className="text-base font-semibold text-error">{title}</h3>
          <p className="text-sm text-ink/90">{message}</p>
          {onRetry && (
            <div className="pt-2">
              <Button variant="secondary" size="sm" onClick={onRetry}>
                {retryLabel}
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
