import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import Sidebar from "./Sidebar.jsx";
import ThemeToggle from "./ThemeToggle.jsx";
import { checkHealth } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import { LogOut, User } from "lucide-react";

const Shell = ({ children }) => {
  const [online, setOnline] = useState(false);
  const { user, logout } = useAuth();

  useEffect(() => {
    let mounted = true;
    const ping = async () => {
      try {
        const data = await checkHealth();
        if (mounted) {
          const isUp = Boolean(
            data?.status === "healthy" ||
            data?.status === "ok" ||
            data?.status === "running" ||
            data?.ok === true ||
            data?.database === "connected"
          );
          setOnline(isUp);
        }
      } catch (error) {
        if (mounted) setOnline(false);
      }
    };
    ping();
    const interval = setInterval(ping, 8000);
    return () => { mounted = false; clearInterval(interval); };
  }, []);

  return (
    <div className="min-h-screen transition-colors duration-300">
      <div className="flex">
        {user ? <Sidebar /> : null}
        <main className="flex-1 min-w-0 px-6 py-8 lg:px-10">
          <div className="mb-6 flex items-center justify-end gap-3">
            {user && (
              <div className="flex items-center gap-2 rounded-full border border-subtle bg-card px-3 py-1.5 text-xs">
                <User size={14} className="text-muted" />
                <span className="text-secondary">{user.name || user.username}</span>
                <button
                  onClick={logout}
                  className="ml-1 rounded-full p-1 text-muted hover:bg-hover hover:text-error transition"
                  title="Logout"
                >
                  <LogOut size={14} />
                </button>
              </div>
            )}
            <ThemeToggle />
            <div className="flex items-center gap-2 rounded-full border border-subtle bg-card px-3 py-1 text-xs">
              <span
                className={`h-2 w-2 rounded-full ${
                  online ? "bg-success" : "bg-error"
                }`}
              />
              <span className="text-secondary">
                Backend {online ? "Connected" : "Offline"}
              </span>
            </div>
          </div>
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.3 }}
          >
            {children}
          </motion.div>
        </main>
      </div>
    </div>
  );
};

export default Shell;