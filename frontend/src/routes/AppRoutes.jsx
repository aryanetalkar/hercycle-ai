import { Route, Routes } from "react-router-dom";
import PublicLayout from "../components/layout/PublicLayout";
import AuthComingSoon from "../pages/AuthComingSoon";
import Landing from "../pages/Landing";
import NotFound from "../pages/NotFound";
import Privacy from "../pages/Privacy";
import Status from "../pages/Status";

export default function AppRoutes() {
  return (
    <PublicLayout>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/status" element={<Status />} />
        <Route path="/login" element={<AuthComingSoon mode="login" />} />
        <Route path="/register" element={<AuthComingSoon mode="register" />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </PublicLayout>
  );
}
