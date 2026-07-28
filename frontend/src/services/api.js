import axios from "axios";

const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:5000";

const api = axios.create({
  baseURL: API_BASE,
  timeout: 20000,
});

api.interceptors.request.use((config) => {
  try {
    const raw = localStorage.getItem("yana_token");
    if (raw) {
      config.headers.Authorization = `Bearer ${raw}`;
    }
  } catch (_) {}
  return config;
});

export const uploadPractice = async (file) => {
  console.log("POST /upload", file?.name);
  const formData = new FormData();
  formData.append("file", file);
  const response = await api.post("/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
};

export const getRealtimeFeedback = async (sa) => {
  console.log("GET /realtime", { sa });
  const response = await api.get("/realtime", {
    params: sa ? { sa } : {},
  });
  return response.data;
};

export const startSession = async (lesson, swaras = null) => {
  console.log("POST /start-session", { lesson, swaras });
  const payload = { lesson };
  if (Array.isArray(swaras) && swaras.length) {
    payload.swaras = swaras;
  }
  const response = await api.post("/start-session", payload);
  return response.data;
};

export const practiceStep = async (payload) => {
  console.log("POST /practice-step");
  const response = await api.post("/practice-step", payload || {}, {
    headers: { "Content-Type": "application/json" },
  });
  return response.data;
};

export const calibrateSa = async (duration = 3.0) => {
  console.log("POST /calibrate/sa", { duration });
  const response = await api.post(
    "/calibrate/sa",
    { duration },
    { headers: { "Content-Type": "application/json" }, timeout: 30000 }
  );
  return response.data;
};

export const saveCalibration = async (payload) => {
  console.log("POST /calibrate/sa/save", payload);
  const response = await api.post("/calibrate/sa/save", payload, {
    headers: { "Content-Type": "application/json" },
  });
  return response.data;
};

export const getLatestCalibration = async () => {
  const response = await api.get("/calibrate/sa");
  return response.data;
};

const withUser = (payload = {}) => {
  try {
    const userRaw = localStorage.getItem("yana_user") || localStorage.getItem("user");
    if (!userRaw) return payload;
    try {
      const user = JSON.parse(userRaw);
      if (user?.username) {
        return { ...payload, username: user.username };
      }
    } catch (_parseError) {
      if (typeof userRaw === "string" && userRaw.trim()) {
        return { ...payload, username: userRaw.trim() };
      }
    }
  } catch (err) {
    // ignore parse error
  }
  return payload;
};

export const getCourses = async () => {
  const response = await api.get("/courses", { params: withUser({}) });
  return response.data;
};

export const getCourse = async (chapterId) => {
  const response = await api.get(`/course/${chapterId}`, { params: withUser({}) });
  return response.data;
};

export const completeVideo = async (chapterId) => {
  const response = await api.post(
    "/complete-video",
    withUser({ chapter_id: chapterId }),
    { headers: { "Content-Type": "application/json" } }
  );
  return response.data;
};

export const submitQuiz = async (chapterId, answers) => {
  const response = await api.post(
    "/submit-quiz",
    withUser({ chapter_id: chapterId, answers }),
    { headers: { "Content-Type": "application/json" } }
  );
  return response.data;
};

export const completePractice = async (chapterId, accuracy) => {
  const response = await api.post(
    "/complete-practice",
    withUser({ chapter_id: chapterId, accuracy }),
    { headers: { "Content-Type": "application/json" } }
  );
  return response.data;
};

export const getProgress = async () => {
  const response = await api.get("/progress", { params: withUser({}) });
  return response.data;
};

export const getAchievements = async () => {
  const response = await api.get("/achievements", { params: withUser({}) });
  return response.data;
};

export const adminUploadVideo = async (file) => {
  const formData = new FormData();
  formData.append("file", file);
  const response = await api.post("/admin/courses/upload-video", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
};

export const adminUpsertChapter = async (chapter) => {
  const response = await api.post(
    "/admin/courses/upsert-chapter",
    { chapter },
    { headers: { "Content-Type": "application/json" } }
  );
  return response.data;
};

export const adminDeleteChapter = async (chapterId) => {
  const response = await api.post(
    "/admin/courses/delete-chapter",
    { chapter_id: chapterId },
    { headers: { "Content-Type": "application/json" } }
  );
  return response.data;
};

export const adminListCourses = async () => {
  const response = await api.get("/admin/courses");
  return response.data;
};

export const saveSession = async () => {
  console.log("POST /save-session");
  const response = await api.post("/save-session");
  return response.data;
};

export const fetchSessions = async () => {
  console.log("GET /sessions");
  const response = await api.get("/sessions");
  return response.data;
};

export const registerUser = async (payload) => {
  const response = await api.post("/register", payload, {
    headers: { "Content-Type": "application/json" },
  });
  const data = response.data;
  if (data.token) {
    localStorage.setItem("yana_token", data.token);
    localStorage.setItem("yana_user", JSON.stringify({
      username: data.username,
      email: data.email,
      name: data.name,
    }));
  }
  return data;
};

export const loginUser = async (payload) => {
  const response = await api.post("/login", payload, {
    headers: { "Content-Type": "application/json" },
  });
  const data = response.data;
  if (data.token) {
    localStorage.setItem("yana_token", data.token);
    localStorage.setItem("yana_user", JSON.stringify({
      username: data.username,
      email: data.email,
      name: data.name,
      avatar_url: data.avatar_url,
    }));
  }
  return data;
};

export const googleAuth = async (credential) => {
  const response = await api.post("/auth/google", { credential }, {
    headers: { "Content-Type": "application/json" },
  });
  const data = response.data;
  if (data.token) {
    localStorage.setItem("yana_token", data.token);
    localStorage.setItem("yana_user", JSON.stringify({
      username: data.username,
      email: data.email,
      name: data.name,
      avatar_url: data.avatar_url,
    }));
  }
  return data;
};

export const logout = () => {
  localStorage.removeItem("yana_token");
  localStorage.removeItem("yana_user");
  localStorage.removeItem("user");
};

export const askChatbot = async (message) => {
  console.log("POST /chat", message);
  const response = await api.post("/chat", { message }, {
    headers: { "Content-Type": "application/json" },
    timeout: 60000,
  });
  return response.data;
};

export const getChatStatus = async () => {
  const response = await api.get("/chat/status");
  return response.data;
};

export const rebuildChatIndex = async () => {
  const response = await api.post("/chat/rebuild");
  return response.data;
};

export const checkHealth = async () => {
  console.log("GET /health");
  const response = await api.get("/health");
  return response.data;
};

export const uploadLesson = async (file, payload) => {
  const formData = new FormData();
  formData.append("file", file);
  if (payload?.lesson_name) {
    formData.append("lesson_name", payload.lesson_name);
  }
  if (payload?.raga) {
    formData.append("raga", payload.raga);
  }
  const response = await api.post("/lessons/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
};

export const fetchLessons = async () => {
  const response = await api.get("/lessons");
  return response.data;
};

export const fetchRagas = async () => {
  const response = await api.get("/ragas");
  return response.data;
};

export const ragaPractice = async (payload) => {
  const response = await api.post("/raga-practice", payload, {
    headers: { "Content-Type": "application/json" },
  });
  return response.data;
};

export default api;
