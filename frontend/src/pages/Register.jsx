import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import { Button, Card, Input, Toast } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    password_confirmation: "",
    is_adult: false,
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function validateClient() {
    const errors = {};
    if (form.name.trim().length < 2) {
      errors.name = "Please enter your name (at least 2 characters).";
    }
    if (!form.email.trim() || !form.email.includes("@")) {
      errors.email = "Please enter a valid email address.";
    }
    if (form.password.length < 8) {
      errors.password = "Password must be at least 8 characters long.";
    }
    if (form.password !== form.password_confirmation) {
      errors.password_confirmation = "Passwords do not match.";
    }
    if (!form.is_adult) {
      errors.is_adult = "You must confirm that you are 18 or older.";
    }
    return errors;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setFormError("");
    const clientErrors = validateClient();
    setFieldErrors(clientErrors);
    if (Object.keys(clientErrors).length > 0) {
      return;
    }

    setSubmitting(true);
    try {
      await register({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
        password_confirmation: form.password_confirmation,
        is_adult: form.is_adult,
      });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      const apiErr = err.response?.data?.error;
      if (apiErr?.fields) {
        const mapped = {};
        for (const [key, msgs] of Object.entries(apiErr.fields)) {
          mapped[key] = Array.isArray(msgs) ? msgs[0] : String(msgs);
        }
        setFieldErrors(mapped);
      }
      setFormError(
        apiErr?.message ||
          "Unable to reach the server. Please check your connection and try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-12 sm:px-6">
      <Card className="space-y-6">
        <div className="space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-primary">
            Adults 18+ Only
          </p>
          <h1 className="text-2xl font-semibold text-ink">
            Create your account
          </h1>
          <p className="text-sm text-muted">
            Start tracking your cycle privately with cited educational support.
          </p>
        </div>

        {formError && (
          <Toast
            tone="error"
            message={formError}
            onDismiss={() => setFormError("")}
          />
        )}

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <Input
            label="Full name"
            name="name"
            type="text"
            autoComplete="name"
            required
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            error={fieldErrors.name}
            placeholder="Your name"
          />

          <Input
            label="Email address"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            error={fieldErrors.email}
            placeholder="you@example.com"
          />

          <div className="relative">
            <Input
              label="Password"
              name="password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              required
              hint="Minimum 8 characters."
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              error={fieldErrors.password}
              className="pr-11"
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute right-3 top-[34px] rounded-lg p-1 text-muted hover:text-ink cursor-pointer"
            >
              {showPassword ? (
                <EyeOff className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Eye className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>

          <div className="relative">
            <Input
              label="Confirm password"
              name="password_confirmation"
              type={showConfirm ? "text" : "password"}
              autoComplete="new-password"
              required
              value={form.password_confirmation}
              onChange={(e) =>
                setForm({ ...form, password_confirmation: e.target.value })
              }
              error={fieldErrors.password_confirmation}
              className="pr-11"
            />
            <button
              type="button"
              onClick={() => setShowConfirm((prev) => !prev)}
              aria-label={
                showConfirm ? "Hide confirmation password" : "Show confirmation password"
              }
              className="absolute right-3 top-[34px] rounded-lg p-1 text-muted hover:text-ink cursor-pointer"
            >
              {showConfirm ? (
                <EyeOff className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Eye className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>

          <div className="space-y-1">
            <label className="flex items-start gap-2.5 text-sm text-ink cursor-pointer">
              <input
                type="checkbox"
                checked={form.is_adult}
                onChange={(e) =>
                  setForm({ ...form, is_adult: e.target.checked })
                }
                aria-invalid={fieldErrors.is_adult ? "true" : undefined}
                className="mt-1 h-4 w-4 rounded border-lavender text-primary accent-primary"
              />
              <span>
                I confirm that I am <strong>18 years of age or older</strong>.
              </span>
            </label>
            {fieldErrors.is_adult && (
              <p role="alert" className="text-xs font-medium text-error">
                {fieldErrors.is_adult}
              </p>
            )}
          </div>

          <Button
            type="submit"
            loading={submitting}
            disabled={submitting}
            className="w-full"
          >
            {submitting ? "Creating account…" : "Create account"}
          </Button>
        </form>

        <p className="text-center text-sm text-muted">
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-primary hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
