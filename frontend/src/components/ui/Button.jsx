import Spinner from "./Spinner";

const VARIANT_CLASSES = {
  primary:
    "bg-primary text-white hover:bg-primary-hover shadow-sm disabled:opacity-50",
  secondary:
    "bg-lavender-light text-primary hover:bg-lavender/30 border border-lavender/40 disabled:opacity-50",
  ghost:
    "bg-transparent text-ink hover:bg-lavender-light/70 disabled:opacity-50",
  danger:
    "bg-error text-white hover:opacity-90 shadow-sm disabled:opacity-50",
};

const SIZE_CLASSES = {
  sm: "px-3 py-1.5 text-sm rounded-xl",
  md: "px-4 py-2.5 text-sm rounded-xl",
  lg: "px-6 py-3 text-base rounded-xl",
};

export default function Button({
  children,
  variant = "primary",
  size = "md",
  type = "button",
  loading = false,
  disabled = false,
  className = "",
  ...props
}) {
  const isDisabled = disabled || loading;

  return (
    <button
      type={type}
      disabled={isDisabled}
      className={`inline-flex items-center justify-center gap-2 font-medium transition-colors duration-200 cursor-pointer disabled:cursor-not-allowed ${
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary
      } ${SIZE_CLASSES[size] || SIZE_CLASSES.md} ${className}`}
      {...props}
    >
      {loading && <Spinner size="sm" label="" />}
      <span>{children}</span>
    </button>
  );
}
