# Phase 2 Learning Guide: Design System & Public Landing Page

## What Was Built

In Phase 2, we built a calm, accessible design system and public-facing pages in `frontend/src/`:
- **Tailwind v4 Theme Tokens (`styles/index.css` & `index.html`):** Configured the blueprint's palette (`#6D55A3` primary, `#B7A6D9` lavender, `#EFEAF8` light purple, `#E9B8C4` soft pink accent, `#FBF7F2` cream background, `#FFFFFF` surface, `#2B2438` ink, `#665F73` muted, `#B3261E` error), `Fraunces` display font, `Inter` body font, 16px base, and `prefers-reduced-motion` support.
- **Reusable UI Library (`components/ui/`):** Built `Button`, `Input`, `Select`, `Textarea`, `Card`, `Modal`, `Toast`, `Spinner`, `EmptyState`, and `ErrorState`, exported via `components/ui/index.js`.
- **Layout & Resilience (`components/layout/`):** Built `PublicNavbar` (with skip-to-content link and mobile menu), `PublicFooter` (with educational/18+ notice), `PublicLayout`, and `ErrorBoundary`.
- **Public Pages & Routing (`pages/` & `routes/AppRoutes.jsx`):** Built `Landing.jsx` (hero, feature overview, how Luna AI uses sources, privacy promise, medical disclaimer), `Privacy.jsx`, `NotFound.jsx`, `AuthComingSoon.jsx` (`/login` and `/register`), and moved the health check page to `/status` (`Status.jsx`).

## Why Each Part Exists

- **CSS Theme Tokens (`@theme`):** Defining colors and fonts once in `index.css` keeps every component consistent and makes future theme adjustments a single-line change.
- **Accessible UI Primitives:** Centralizing `useId()` label associations, `aria-invalid`, `role="alert"`, `Escape`-key modal closing, and visible focus rings in `components/ui/` ensures every form and screen in later phases inherits WCAG AA accessibility automatically.
- **Error Boundary:** Catching unexpected React render errors at the root prevents a blank white screen and gives the user a calm recovery option.

## How Data Flows

1. `App.jsx` wraps `BrowserRouter` and `AppRoutes` inside `ErrorBoundary`.
2. `AppRoutes` renders `PublicLayout` around the matched page (`/`, `/privacy`, `/status`, `/login`, `/register`, or `*` for 404).
3. On `/status`, `Status.jsx` calls `apiClient.get("/health")` and renders `Spinner` while loading, status badges on `200 OK`, or `ErrorState` with a retry button on failure.

## 5 Viva Questions & Answers

1. **How does Tailwind CSS v4 configure custom colors and fonts compared to v3?**
   *Answer:* Tailwind v4 uses CSS-first configuration via `@theme` in `index.css` (e.g., `--color-primary: #6D55A3;`) instead of a `tailwind.config.js` file, and integrates directly into Vite with `@tailwindcss/vite`.

2. **Why do `Input`, `Select`, and `Textarea` use React's `useId()` hook?**
   *Answer:* `useId()` generates a unique, stable ID so `<label htmlFor={id}>` and `aria-describedby` always match their input element even if multiple instances of the component are rendered on the same page.

3. **What is a React Error Boundary and what can it not catch?**
   *Answer:* An Error Boundary is a class component implementing `getDerivedStateFromError` to catch JavaScript errors during rendering or lifecycle methods of child components and display a fallback UI. It does not catch errors inside event handlers or async `try/catch` blocks.

4. **How do we ensure keyboard navigation and reduced-motion accessibility?**
   *Answer:* We provide a "Skip to content" link in `PublicNavbar`, visible `:focus-visible` outlines, `Escape`-key handling on `Modal`, semantic `<nav>`/`<main>`/`<footer>` landmarks, and a `@media (prefers-reduced-motion: reduce)` rule that disables transitions/animations.

5. **Why does the landing page avoid statistics, testimonials, and fertility claims?**
   *Answer:* HerCycle AI is an educational tool only (not a diagnostic or fertility/contraception predictor), and inventing statistics or endorsements would violate product safety and truthfulness rules.
