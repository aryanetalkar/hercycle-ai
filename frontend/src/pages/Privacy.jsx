import { Link } from "react-router-dom";
import { CheckCircle2, Lock, ShieldAlert } from "lucide-react";
import { Card } from "../components/ui";

const PRINCIPLES = [
  {
    title: "Minimal personal information",
    detail:
      "We collect only your name, email, password, 18+ age confirmation, and the cycle, symptom, mood, or journal records you choose to enter. We never ask for your date of birth.",
  },
  {
    title: "Opt-in AI personalization",
    detail:
      "AI record personalization is turned off by default. Journal entries require both your general AI consent and per-entry opt-in before they are ever included in a prompt.",
  },
  {
    title: "Private records stay out of the vector store",
    detail:
      "Your personal health records are stored only in MySQL and filtered by your authenticated user ID. They are never embedded or stored in ChromaDB.",
  },
  {
    title: "Export and deletion controls",
    detail:
      "You can export your data, clear your health records, delete chat history, or delete your account permanently.",
  },
];

export default function Privacy() {
  return (
    <div className="mx-auto max-w-4xl space-y-8 px-4 py-12 sm:px-6">
      <div className="space-y-3">
        <p className="text-xs font-semibold uppercase tracking-wider text-primary">
          Privacy &amp; Safety
        </p>
        <h1 className="text-3xl font-semibold text-ink sm:text-4xl">
          How HerCycle AI protects your data
        </h1>
        <p className="text-base text-muted">
          Your menstrual health records belong to you. Here is how privacy and
          consent are built into the platform.
        </p>
      </div>

      <div className="grid gap-5 sm:grid-cols-2">
        {PRINCIPLES.map((item) => (
          <Card key={item.title} className="space-y-2">
            <div className="flex items-center gap-2 text-primary">
              <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
              <h2 className="text-lg font-semibold text-ink">{item.title}</h2>
            </div>
            <p className="text-sm leading-relaxed text-muted">{item.detail}</p>
          </Card>
        ))}
      </div>

      <Card className="space-y-3 border-lavender">
        <div className="flex items-center gap-2.5 text-primary">
          <Lock className="h-5 w-5" aria-hidden="true" />
          <h2 className="text-xl font-semibold text-ink">
            Gemini API &amp; Demo Mode Notice
          </h2>
        </div>
        <p className="text-sm leading-relaxed text-muted">
          Questions asked in Luna AI are sent to Google&apos;s Gemini API for
          answer generation, even when record personalization is turned off. On
          the unpaid tier, Google&apos;s terms prohibit submitting real
          sensitive or personal health data—so demo mode displays a notice to
          use fictional data unless deployed on a paid Gemini tier.
        </p>
      </Card>

      <Card className="space-y-3 border-accent-pink/60">
        <div className="flex items-center gap-2.5 text-primary">
          <ShieldAlert className="h-5 w-5" aria-hidden="true" />
          <h2 className="text-xl font-semibold text-ink">
            18+ &amp; Educational Scope
          </h2>
        </div>
        <p className="text-sm leading-relaxed text-muted">
          HerCycle AI is intended strictly for adults aged 18 and older as an
          educational tool. It does not provide medical diagnosis, prescriptions,
          dosing advice, or fertility/contraception predictions.
        </p>
      </Card>

      <div className="flex flex-wrap gap-3">
        <Link
          to="/"
          className="rounded-xl border border-lavender/60 bg-surface px-4 py-2.5 text-sm font-medium text-ink hover:bg-lavender-light transition-colors"
        >
          ← Back to home
        </Link>
        <Link
          to="/register"
          className="rounded-xl bg-primary px-4 py-2.5 text-sm font-medium text-white hover:bg-primary-hover transition-colors"
        >
          Create account
        </Link>
      </div>
    </div>
  );
}
