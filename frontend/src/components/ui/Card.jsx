export default function Card({
  children,
  as: Component = "div",
  padding = "p-6",
  className = "",
  ...props
}) {
  return (
    <Component
      className={`rounded-2xl bg-surface border border-lavender-light shadow-[var(--shadow-soft)] ${padding} ${className}`}
      {...props}
    >
      {children}
    </Component>
  );
}
