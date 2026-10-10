import { createContext, useCallback, useContext, useMemo, useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { loginUser, registerUser, logout as apiLogout } from "../services/api";

const AuthContext = createContext({
  user: null,
  token: null,
  loading: true,
  login: () => {},
  register: () => {},
  logout: () => {},
  googleLogin: () => {},
});

export const useAuth = () => useContext(AuthContext);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem("yana_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem("yana_token"));
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(false);
  }, []);

  const isUserAdmin = (u) => {
    if (!u) return false;
    if (u.role === "admin") return true;
    const email = (u.email || "").toLowerCase();
    const uname = (u.username || "").toLowerCase();
    return email === "shreyab232@gmail.com" || uname === "shreyab232";
  };

  const saveAuth = useCallback((token, userData) => {
    const role = isUserAdmin(userData) ? "admin" : (userData?.role || "user");
    const userWithRole = { ...userData, role };
    localStorage.setItem("yana_token", token);
    localStorage.setItem("yana_user", JSON.stringify(userWithRole));
    setToken(token);
    setUser(userWithRole);
  }, []);

  const clearAuth = useCallback(() => {
    localStorage.removeItem("yana_token");
    localStorage.removeItem("yana_user");
    setToken(null);
    setUser(null);
  }, []);

  const login = useCallback(async (payload) => {
    const data = await loginUser(payload);
    saveAuth(data.token, {
      username: data.username,
      email: data.email,
      name: data.name,
      avatar_url: data.avatar_url,
      role: data.role,
    });
    return data;
  }, [saveAuth]);

  const register = useCallback(async (payload) => {
    const data = await registerUser(payload);
    saveAuth(data.token, {
      username: data.username,
      email: data.email,
      name: data.name,
      role: data.role,
    });
    return data;
  }, [saveAuth]);

  const logout = useCallback(() => {
    apiLogout();
    clearAuth();
  }, [clearAuth]);

  const googleLogin = useCallback(async (credential) => {
    const { default: api } = await import("../services/api");
    const response = await api.post("/auth/google", { credential });
    const data = response.data;
    if (data.token) {
      saveAuth(data.token, {
        username: data.username,
        email: data.email,
        name: data.name,
        avatar_url: data.avatar_url,
        role: data.role,
      });
    }
    return data;
  }, [saveAuth]);

  const value = useMemo(() => ({
    user,
    token,
    loading,
    isAdmin: isUserAdmin(user),
    login,
    register,
    logout,
    googleLogin,
  }), [user, token, loading, login, register, logout, googleLogin]);

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};

export default AuthProvider;