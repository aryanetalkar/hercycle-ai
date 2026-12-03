export default function Spinner({ size = "md", label = "Loading..." }) {
  const sizeClass = size === "sm" ? "h-4 w-4 border-2" : "h-6 w-6 border-2";

  return (
    <span role="status" className="inline-flex items-center gap-2.5 text-sm text-muted">
      <span
        aria-hidden="true"
        className={`${sizeClass} rounded-full border-lavender border-t-primary animate-spin`}
      />
      {label && <span>{label}</span>}
    </span>
  );
}
