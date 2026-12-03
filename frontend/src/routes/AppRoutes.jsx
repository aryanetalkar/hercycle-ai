import { Route, Routes } from "react-router-dom";
import PublicLayout from "../components/layout/PublicLayout";
import Dashboard from "../pages/Dashboard";
import Landing from "../pages/Landing";
import Login from "../pages/Login";
import NotFound from "../pages/NotFound";
import Privacy from "../pages/Privacy";
import Register from "../pages/Register";
import Status from "../pages/Status";
import { ProtectedRoute, PublicOnlyRoute } from "./ProtectedRoute";

export default function AppRoutes() {
  return (
    <PublicLayout>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/status" element={<Status />} />

        <Route element={<PublicOnlyRoute />}>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
        </Route>

        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<Dashboard />} />
        </Route>

        <Route path="*" element={<NotFound />} />
      </Routes>
    </PublicLayout>
  );
}
