import { lazy, Suspense } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./contexts/AuthContext";

import Dashboard from "./pages/Dashboard.jsx";
import Practice from "./pages/Practice.jsx";
import UploadLesson from "./pages/UploadLesson.jsx";
import RagaMode from "./pages/RagaMode.jsx";
import CoursesPage from "./pages/CoursesPage.jsx";
import ChapterPage from "./pages/ChapterPage.jsx";
import AdminCoursesPage from "./pages/AdminCoursesPage.jsx";
import Shell from "./components/Shell.jsx";
import ToastProvider from "./components/ToastProvider.jsx";
import Login from "./pages/Login.jsx";
import ErrorBoundary from "./components/ErrorBoundary.jsx";

// Keep charting and Markdown libraries out of the initial mobile download.
const Analysis = lazy(() => import("./pages/Analysis.jsx"));
const Chatbot = lazy(() => import("./pages/Chatbot.jsx"));

const RequireAuth = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return children;
};

const RequireAdmin = ({ children }) => {
  const { user, loading, isAdmin } = useAuth();
  if (loading) return null;
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (!isAdmin && user.role !== "admin") {
    return <Navigate to="/courses" replace />;
  }
  return children;
};

const App = () => {
  return (
    <ErrorBoundary>
      <ToastProvider>
        <AuthProvider>
          <Shell>
            <Suspense fallback={<p role="status">Loading…</p>}>
              <Routes>
                <Route path="/login" element={<Login />} />
                <Route path="/" element={<RequireAuth><Dashboard /></RequireAuth>} />
                <Route path="/courses" element={<RequireAuth><CoursesPage /></RequireAuth>} />
                <Route path="/courses/:chapterId" element={<RequireAuth><ChapterPage /></RequireAuth>} />
                <Route path="/practice" element={<RequireAuth><Practice /></RequireAuth>} />
                <Route path="/analysis" element={<RequireAuth><Analysis /></RequireAuth>} />
                <Route path="/upload-lesson" element={<RequireAdmin><UploadLesson /></RequireAdmin>} />
                <Route path="/raga" element={<RequireAuth><RagaMode /></RequireAuth>} />
                <Route path="/chatbot" element={<RequireAuth><Chatbot /></RequireAuth>} />
                <Route path="/admin/courses" element={<RequireAdmin><AdminCoursesPage /></RequireAdmin>} />
              </Routes>
            </Suspense>
          </Shell>
        </AuthProvider>
      </ToastProvider>
    </ErrorBoundary>
  );
};

export default App;