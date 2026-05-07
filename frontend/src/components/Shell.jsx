import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import Sidebar from "./Sidebar.jsx";
import { checkHealth } from "../services/api";

const Shell = ({ children }) => {
  const [online, setOnline] = useState(false);

  useEffect(() => {
    let mounted = true;
    const ping = async () => {
      try {
        const data = await checkHealth();
        if (mounted) {
          setOnline(data?.status === "ok" || data?.status === "running");
        }
      } catch (error) {
        if (mounted) {
          setOnline(false);
        }
      }
    };

    ping();
    const interval = setInterval(ping, 8000);
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, []);

  const user = localStorage.getItem("user");

  return (
    <div className="min-h-screen bg-night-950 text-white">
      <div className="flex">
        {user ? <Sidebar /> : null}
        <main className="flex-1 px-6 py-8 lg:px-10">
          <div className="flex justify-end">
            <div className="flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs">
              <span
                className={`h-2 w-2 rounded-full ${
                  online ? "bg-aurora-400" : "bg-rose-500"
                }`}
              />
              <span className="text-white/70">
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
