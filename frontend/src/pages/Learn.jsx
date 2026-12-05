import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, Search } from "lucide-react";
import { listEducationRequest } from "../api/education";
import { Card, EmptyState, ErrorState, Input, Spinner } from "../components/ui";

export default function Learn() {
  const [items, setItems] = useState([]);
  const [categories, setCategories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState("");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("loading");

  const loadArticles = useCallback(async () => {
    setStatus("loading");
    try {
      const params = {};
      if (selectedCategory) params.category = selectedCategory;
      if (query.trim()) params.q = query.trim();
      const data = await listEducationRequest(params);
      setItems(data.items || []);
      setCategories(data.categories || []);
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, [selectedCategory, query]);

  useEffect(() => {
    loadArticles();
  }, [loadArticles]);

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-10 sm:px-6">
      <div className="space-y-2">
        <p className="text-xs font-semibold uppercase tracking-wider text-primary">
          Health Education Library
        </p>
        <h1 className="text-3xl font-semibold text-ink sm:text-4xl">
          Learn about menstrual health
        </h1>
        <p className="max-w-2xl text-base text-muted">
          Educational guides summarized from trusted public health organizations
          including the NHS, WHO, MedlinePlus, and the U.S. Office on Women&apos;s
          Health.
        </p>
      </div>

      <Card padding="p-4" className="space-y-4">
        <div className="relative">
          <Input
            label="Search articles"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by topic, e.g. cramps, PCOS, iron…"
            className="pl-10"
          />
          <Search
            className="pointer-events-none absolute left-3.5 top-[38px] h-4 w-4 text-muted"
            aria-hidden="true"
          />
        </div>

        <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by category">
          <button
            type="button"
            onClick={() => setSelectedCategory("")}
            aria-pressed={selectedCategory === ""}
            className={`rounded-full px-3.5 py-1.5 text-sm font-medium cursor-pointer ${
              selectedCategory === ""
                ? "bg-primary text-white"
                : "bg-lavender-light text-ink hover:bg-lavender/40"
            }`}
          >
            All topics
          </button>
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setSelectedCategory(cat)}
              aria-pressed={selectedCategory === cat}
              className={`rounded-full px-3.5 py-1.5 text-sm font-medium cursor-pointer ${
                selectedCategory === cat
                  ? "bg-primary text-white"
                  : "bg-lavender-light text-ink hover:bg-lavender/40"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </Card>

      {status === "loading" && (
        <div className="flex min-h-[25vh] items-center justify-center">
          <Spinner label="Loading articles…" />
        </div>
      )}

      {status === "error" && (
        <ErrorState
          title="Could not load education articles"
          message="Please try again."
          onRetry={loadArticles}
        />
      )}

      {status === "success" && items.length === 0 && (
        <EmptyState
          icon={BookOpen}
          title="No matching articles"
          description="Try clearing your search or selecting another category."
        />
      )}

      {status === "success" && items.length > 0 && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((art) => (
            <Card key={art.slug} className="flex flex-col justify-between gap-4">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="rounded-full bg-lavender-light px-2.5 py-0.5 text-xs font-medium text-primary">
                    {art.category}
                  </span>
                  <span className="text-[11px] text-muted">
                    {art.reference_count} reference(s)
                  </span>
                </div>
                <h2 className="text-lg font-semibold text-ink">{art.title}</h2>
                <p className="text-sm leading-relaxed text-muted">
                  {art.summary}
                </p>
              </div>
              <Link
                to={`/learn/${art.slug}`}
                className="text-sm font-medium text-primary hover:underline"
              >
                Read article →
              </Link>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
