import { Routes, Route, Navigate } from "react-router-dom";

import Dashboard from "./pages/Dashboard.jsx";
import Practice from "./pages/Practice.jsx";
import Analysis from "./pages/Analysis.jsx";
import Chatbot from "./pages/Chatbot.jsx";
import UploadLesson from "./pages/UploadLesson.jsx";
import RagaMode from "./pages/RagaMode.jsx";
import CoursesPage from "./pages/CoursesPage.jsx";
import ChapterPage from "./pages/ChapterPage.jsx";
import AdminCoursesPage from "./pages/AdminCoursesPage.jsx";
import Shell from "./components/Shell.jsx";
import ToastProvider from "./components/ToastProvider.jsx";
import Login from "./pages/Login.jsx";

const RequireAuth = ({ children }) => {
  const user = localStorage.getItem("user");
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return children;
};

const App = () => {
  return (
    <ToastProvider>
      <Shell>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route
            path="/"
            element={
              <RequireAuth>
                <Dashboard />
              </RequireAuth>
            }
          />
          <Route
            path="/courses"
            element={
              <RequireAuth>
                <CoursesPage />
              </RequireAuth>
            }
          />
          <Route
            path="/courses/:chapterId"
            element={
              <RequireAuth>
                <ChapterPage />
              </RequireAuth>
            }
          />
          <Route
            path="/practice"
            element={
              <RequireAuth>
                <Practice />
              </RequireAuth>
            }
          />
          <Route
            path="/analysis"
            element={
              <RequireAuth>
                <Analysis />
              </RequireAuth>
            }
          />
          <Route
            path="/upload-lesson"
            element={
              <RequireAuth>
                <UploadLesson />
              </RequireAuth>
            }
          />
          <Route
            path="/raga"
            element={
              <RequireAuth>
                <RagaMode />
              </RequireAuth>
            }
          />
          <Route
            path="/chatbot"
            element={
              <RequireAuth>
                <Chatbot />
              </RequireAuth>
            }
          />
          <Route
            path="/admin/courses"
            element={
              <RequireAuth>
                <AdminCoursesPage />
              </RequireAuth>
            }
          />
        </Routes>
      </Shell>
    </ToastProvider>
  );
};

export default App;
