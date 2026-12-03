import { Link } from "react-router-dom";

export default function PublicFooter() {
  return (
    <footer className="border-t border-lavender-light bg-surface">
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
          <div className="max-w-md space-y-2">
            <p className="font-[family-name:var(--font-display)] text-base font-semibold text-ink">
              HerCycle AI
            </p>
            <p className="text-xs leading-relaxed text-muted">
              Educational menstrual health and wellness platform for adults 18+.
              HerCycle AI does not provide medical diagnosis, prescriptions,
              dosing advice, or fertility/contraception predictions.
            </p>
          </div>

          <nav aria-label="Footer navigation" className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
            <Link to="/" className="text-muted hover:text-primary transition-colors">
              Home
            </Link>
            <Link to="/privacy" className="text-muted hover:text-primary transition-colors">
              Privacy Promise
            </Link>
            <Link to="/status" className="text-muted hover:text-primary transition-colors">
              System Status
            </Link>
            <Link to="/login" className="text-muted hover:text-primary transition-colors">
              Sign in
            </Link>
            <Link to="/register" className="text-muted hover:text-primary transition-colors">
              Register
            </Link>
          </nav>
        </div>

        <div className="mt-6 border-t border-lavender-light pt-4 text-xs text-muted">
          Demo environment uses fictional health data unless configured on a paid Gemini tier.
        </div>
      </div>
    </footer>
  );
}
