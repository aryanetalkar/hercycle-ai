import { Link, Route, Routes } from "react-router-dom";
import AppShell from "../components/layout/AppShell";
import PublicLayout from "../components/layout/PublicLayout";
import { Card } from "../components/ui";
import AdminKnowledge from "../pages/AdminKnowledge";
import Article from "../pages/Article";
import CalendarPage from "../pages/CalendarPage";
import Dashboard from "../pages/Dashboard";
import Insights from "../pages/Insights";
import Journal from "../pages/Journal";
import Landing from "../pages/Landing";
import Learn from "../pages/Learn";
import Login from "../pages/Login";
import Luna from "../pages/Luna";
import Mood from "../pages/Mood";
import NotFound from "../pages/NotFound";
import Periods from "../pages/Periods";
import Privacy from "../pages/Privacy";
import Profile from "../pages/Profile";
import Register from "../pages/Register";
import Reminders from "../pages/Reminders";
import Settings from "../pages/Settings";
import Status from "../pages/Status";
import Symptoms from "../pages/Symptoms";
import { ProtectedRoute, PublicOnlyRoute } from "./ProtectedRoute";

function ComingSoon({ title }) {
  return (
    <div className="mx-auto max-w-md py-12">
      <Card className="space-y-3">
        <h1 className="text-xl font-semibold text-ink">{title}</h1>
        <p className="text-sm text-muted">
          This feature is scheduled for an upcoming phase.
        </p>
        <Link
          to="/dashboard"
          className="inline-block text-sm font-medium text-primary hover:underline"
        >
          ← Back to Dashboard
        </Link>
      </Card>
    </div>
  );
}

export default function AppRoutes() {
  return (
    <Routes>
      {/* Public routes */}
      <Route
        path="/"
        element={
          <PublicLayout>
            <Landing />
          </PublicLayout>
        }
      />
      <Route
        path="/privacy"
        element={
          <PublicLayout>
            <Privacy />
          </PublicLayout>
        }
      />
      <Route
        path="/status"
        element={
          <PublicLayout>
            <Status />
          </PublicLayout>
        }
      />
      <Route
        path="/learn"
        element={
          <PublicLayout>
            <Learn />
          </PublicLayout>
        }
      />
      <Route
        path="/learn/:slug"
        element={
          <PublicLayout>
            <Article />
          </PublicLayout>
        }
      />

      {/* Public-only auth routes */}
      <Route element={<PublicOnlyRoute />}>
        <Route
          path="/login"
          element={
            <PublicLayout>
              <Login />
            </PublicLayout>
          }
        />
        <Route
          path="/register"
          element={
            <PublicLayout>
              <Register />
            </PublicLayout>
          }
        />
      </Route>

      {/* Protected logged-in routes */}
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/admin/knowledge" element={<AdminKnowledge />} />
          <Route path="/calendar" element={<CalendarPage />} />
          <Route path="/periods" element={<Periods />} />
          <Route path="/symptoms" element={<Symptoms />} />
          <Route path="/mood" element={<Mood />} />
          <Route path="/journal" element={<Journal />} />
          <Route path="/insights" element={<Insights />} />
          <Route path="/reminders" element={<Reminders />} />
          <Route path="/luna" element={<Luna />} />
        </Route>
      </Route>

      <Route
        path="*"
        element={
          <PublicLayout>
            <NotFound />
          </PublicLayout>
        }
      />
    </Routes>
  );
}
