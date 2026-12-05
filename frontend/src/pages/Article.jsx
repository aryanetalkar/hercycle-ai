import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ExternalLink, ShieldAlert } from "lucide-react";
import { getEducationArticleRequest } from "../api/education";
import { Card, ErrorState, Spinner } from "../components/ui";

export default function Article() {
  const { slug } = useParams();
  const [article, setArticle] = useState(null);
  const [status, setStatus] = useState("loading");
  const [notFound, setNotFound] = useState(false);

  const loadArticle = useCallback(async () => {
    setStatus("loading");
    setNotFound(false);
    try {
      const data = await getEducationArticleRequest(slug);
      setArticle(data.article);
      setStatus("success");
    } catch (err) {
      if (err.response?.status === 404) {
        setNotFound(true);
      }
      setStatus("error");
    }
  }, [slug]);

  useEffect(() => {
    loadArticle();
  }, [loadArticle]);

  if (status === "loading") {
    return (
      <div className="flex min-h-[40vh] items-center justify-center p-6">
        <Spinner label="Loading article…" />
      </div>
    );
  }

  if (notFound) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
        <Card className="space-y-4">
          <h1 className="text-2xl font-semibold text-ink">Article not found</h1>
          <p className="text-sm text-muted">
            We could not find an article matching that address.
          </p>
          <Link to="/learn" className="text-sm font-medium text-primary hover:underline">
            ← Back to Education Library
          </Link>
        </Card>
      </div>
    );
  }

  if (status === "error" || !article) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
        <ErrorState
          title="Could not load article"
          message="Please try again."
          onRetry={loadArticle}
        />
      </div>
    );
  }

  return (
    <article className="mx-auto max-w-3xl space-y-8 px-4 py-10 sm:px-6">
      <div className="space-y-3">
        <Link to="/learn" className="inline-block text-sm font-medium text-primary hover:underline">
          ← Back to Education Library
        </Link>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded-full bg-lavender-light px-3 py-0.5 font-medium text-primary">
            {article.category}
          </span>
          <span className="rounded-full bg-surface border border-lavender-light px-3 py-0.5 text-muted">
            Status: {article.review_status}
          </span>
          <span className="text-muted">
            Last reviewed: {article.last_reviewed}
          </span>
        </div>

        <h1 className="text-3xl font-semibold leading-tight text-ink sm:text-4xl">
          {article.title}
        </h1>
        <p className="text-base leading-relaxed text-muted">{article.summary}</p>
      </div>

      <div className="space-y-6">
        {article.sections.map((sec) => (
          <section key={sec.heading} className="space-y-2">
            <h2 className="text-xl font-semibold text-ink">{sec.heading}</h2>
            <p className="text-base leading-relaxed text-ink/90">{sec.body}</p>
          </section>
        ))}
      </div>

      {/* Seek Medical Care If */}
      <Card className="space-y-3 border-error/30 bg-error-bg/40">
        <div className="flex items-center gap-2 text-error">
          <ShieldAlert className="h-5 w-5 shrink-0" aria-hidden="true" />
          <h2 className="text-lg font-semibold text-error">
            Seek medical care if
          </h2>
        </div>
        <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink">
          {article.seek_care_if.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </Card>

      {/* References */}
      <Card className="space-y-3">
        <h2 className="text-lg font-semibold text-ink">References</h2>
        <ul className="space-y-2 text-sm">
          {article.references.map((ref) => (
            <li key={ref.url} className="flex flex-wrap items-center gap-2">
              <span className="font-medium text-ink">{ref.publisher}:</span>
              <a
                href={ref.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-primary hover:underline break-all"
              >
                <span>{ref.title}</span>
                <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              </a>
            </li>
          ))}
        </ul>
      </Card>

      <p className="text-xs leading-relaxed text-muted border-t border-lavender-light pt-4">
        Educational disclaimer: This article is for general educational
        purposes for adults 18+ and is not a substitute for professional medical
        advice, diagnosis, or treatment.
      </p>
    </article>
  );
}
