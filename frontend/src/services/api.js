import axios from "axios";

const api = axios.create({
  baseURL: "http://127.0.0.1:5000",
  timeout: 20000,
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

export const getRealtimeFeedback = async () => {
  console.log("GET /realtime");
  const response = await api.get("/realtime");
  return response.data;
};

export const startSession = async (lesson) => {
  console.log("POST /start-session", lesson);
  const response = await api.post("/start-session", { lesson });
  return response.data;
};

export const practiceStep = async () => {
  console.log("POST /practice-step");
  const response = await api.post("/practice-step");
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
  console.log("POST /register");
  const response = await api.post("/register", payload, {
    headers: { "Content-Type": "application/json" },
  });
  console.log("/register response", response.data);
  return response.data;
};

export const loginUser = async (payload) => {
  console.log("POST /login");
  const response = await api.post("/login", payload, {
    headers: { "Content-Type": "application/json" },
  });
  console.log("/login response", response.data);
  return response.data;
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

export default api;
