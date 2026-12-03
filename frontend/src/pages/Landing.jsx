import { Link } from "react-router-dom";
import {
  BookOpen,
  Calendar,
  FileText,
  HeartHandshake,
  Lock,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { Card } from "../components/ui";

const FEATURES = [
  {
    icon: Calendar,
    title: "Cycle & Period Tracking",
    description:
      "Log period start and end dates, flow, and view calm calendar summaries with transparent cycle-length estimates.",
  },
  {
    icon: HeartHandshake,
    title: "Symptoms, Mood & Journal",
    description:
      "Record daily symptoms, mood patterns, and private health notes in one organized timeline.",
  },
  {
    icon: BookOpen,
    title: "Referenced Education",
    description:
      "Read clear, accessible guides on menstrual health backed by documented medical references.",
  },
  {
    icon: Sparkles,
    title: "Luna AI Assistant",
    description:
      "Ask menstrual health questions answered from vetted PDFs with inline source citations.",
  },
];

const LUNA_STEPS = [
  {
    step: "1",
    title: "Safety check first",
    description:
      "Urgent symptoms (such as severe pain, fainting, or heavy bleeding) are detected by deterministic rules before any AI call and directed to immediate medical care.",
  },
  {
    step: "2",
    title: "Grounded in vetted PDFs",
    description:
      "Luna retrieves relevant passages from curated medical documents and cites them as [S1], [S2] with title, publisher, and page details.",
  },
  {
    step: "3",
    title: "Optional, consent-first context",
    description:
      "Only if you opt in does Luna summarize your recent cycle patterns. Your personal records are never stored in the shared vector library.",
  },
];

export default function Landing() {
  return (
    <div className="space-y-16 pb-16">
      {/* Hero */}
      <section className="mx-auto max-w-6xl px-4 pt-12 sm:px-6 sm:pt-16">
        <div className="grid items-center gap-10 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-7">
            <span className="inline-flex items-center gap-2 rounded-full border border-lavender/50 bg-lavender-light px-3.5 py-1 text-xs font-semibold text-primary">
              Educational Menstrual Health • Adults 18+
            </span>

            <h1 className="text-3xl font-semibold leading-tight text-ink sm:text-5xl">
              Understand your cycle with calm tracking and cited health knowledge.
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-muted sm:text-lg">
              HerCycle AI brings together private period, symptom, mood, and
              journal tracking with Luna AI—an assistant that answers questions
              from trusted medical documents with transparent citations.
            </p>

            <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
              <Link
                to="/register"
                className="inline-flex items-center justify-center rounded-xl bg-primary px-6 py-3 text-base font-medium text-white shadow-sm hover:bg-primary-hover transition-colors duration-200"
              >
                Create free account
              </Link>
              <Link
                to="/privacy"
                className="inline-flex items-center justify-center rounded-xl border border-lavender/60 bg-surface px-6 py-3 text-base font-medium text-ink hover:bg-lavender-light transition-colors duration-200"
              >
                Read our privacy promise
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <Card className="space-y-4 border-lavender/40">
              <div className="flex items-center justify-between border-b border-lavender-light pb-3">
                <span className="text-sm font-semibold text-ink">
                  Designed around clarity
                </span>
                <span className="rounded-full bg-accent-pink/30 px-2.5 py-0.5 text-xs font-medium text-ink">
                  Source-first AI
                </span>
              </div>
              <ul className="space-y-3 text-sm text-muted">
                <li className="flex items-start gap-2.5">
                  <FileText
                    className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                    aria-hidden="true"
                  />
                  <span>
                    Medical answers include verifiable{" "}
                    <strong className="font-medium text-ink">[S1]</strong>{" "}
                    citations pointing to document title and page number.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <Lock
                    className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                    aria-hidden="true"
                  />
                  <span>
                    Personal records stay in your private database and are only
                    shared with Luna AI when you turn consent on.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <ShieldAlert
                    className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                    aria-hidden="true"
                  />
                  <span>
                    No diagnosis, prescriptions, or fertility/ovulation
                    predictions—educational support only.
                  </span>
                </li>
              </ul>
            </Card>
          </div>
        </div>
      </section>

      {/* Feature Overview */}
      <section className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="max-w-2xl space-y-2">
          <h2 className="text-2xl font-semibold text-ink sm:text-3xl">
            Everything you need in one quiet space
          </h2>
          <p className="text-base text-muted">
            Built for everyday clarity without clutter, advertisements, or
            unverified claims.
          </p>
        </div>

        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map((feature) => {
            const Icon = feature.icon;
            return (
              <Card key={feature.title} className="flex flex-col gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-lavender-light text-primary">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="text-lg font-semibold text-ink">
                  {feature.title}
                </h3>
                <p className="text-sm leading-relaxed text-muted">
                  {feature.description}
                </p>
              </Card>
            );
          })}
        </div>
      </section>

      {/* How Luna AI Uses Sources */}
      <section className="mx-auto max-w-6xl px-4 sm:px-6">
        <Card className="bg-surface p-6 sm:p-10">
          <div className="max-w-2xl space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-primary">
              Retrieval-Augmented Generation
            </p>
            <h2 className="text-2xl font-semibold text-ink sm:text-3xl">
              How Luna AI uses sources
            </h2>
            <p className="text-base text-muted">
              Instead of guessing from general memory, Luna follows a strict
              three-step pipeline for every question.
            </p>
          </div>

          <div className="mt-8 grid gap-6 md:grid-cols-3">
            {LUNA_STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-xl border border-lavender-light bg-cream p-5 space-y-2"
              >
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-primary text-xs font-semibold text-white">
                  {item.step}
                </span>
                <h3 className="text-base font-semibold text-ink">
                  {item.title}
                </h3>
                <p className="text-sm leading-relaxed text-muted">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </Card>
      </section>

      {/* Privacy Promise & Medical Disclaimer */}
      <section className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="grid gap-6 md:grid-cols-2">
          <Card className="space-y-3">
            <div className="flex items-center gap-2.5 text-primary">
              <Lock className="h-5 w-5" aria-hidden="true" />
              <h2 className="text-xl font-semibold text-ink">
                Your Privacy Promise
              </h2>
            </div>
            <p className="text-sm leading-relaxed text-muted">
              We collect only what you choose to record. Every personal query is
              isolated to your account, AI personalization is off by default,
              and you can export or delete your records at any time.
            </p>
            <Link
              to="/privacy"
              className="inline-block text-sm font-medium text-primary hover:underline"
            >
              Read full privacy summary →
            </Link>
          </Card>

          <Card className="space-y-3 border-accent-pink/60">
            <div className="flex items-center gap-2.5 text-primary">
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
              <h2 className="text-xl font-semibold text-ink">
                Educational Medical Disclaimer
              </h2>
            </div>
            <p className="text-sm leading-relaxed text-muted">
              HerCycle AI is an educational wellness tool for adults aged 18 and
              older. It does not diagnose conditions, recommend medications or
              doses, or predict fertility, ovulation, or contraception. Always
              consult a qualified healthcare professional for medical advice.
            </p>
          </Card>
        </div>
      </section>
    </div>
  );
}
