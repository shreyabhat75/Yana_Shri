import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { NavLink } from "react-router-dom";
import Sidebar, { navLinks } from "./Sidebar.jsx";
import ThemeToggle from "./ThemeToggle.jsx";
import { checkHealth } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import { LogOut, User, Menu, X, Wifi, WifiOff, Info, HelpCircle } from "lucide-react";
import { cn } from "../lib/utils";

const Shell = ({ children }) => {
  const [online, setOnline] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [showStatusHelp, setShowStatusHelp] = useState(false);
  const { user, logout, isAdmin } = useAuth();

  const visibleLinks = navLinks.filter((link) => !link.adminOnly || isAdmin);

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
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, []);

  return (
    <div className="min-h-screen transition-colors duration-300 bg-background text-primary">
      {/* Mobile Navigation Drawer */}
      <AnimatePresence>
        {mobileMenuOpen && (
          <>
            {/* Backdrop */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              onClick={() => setMobileMenuOpen(false)}
              className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm lg:hidden"
            />

            {/* Slide-out Sidebar Drawer */}
            <motion.div
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", damping: 25, stiffness: 250 }}
              className="fixed inset-y-0 left-0 z-50 w-72 max-w-[85vw] bg-sidebar border-r border-subtle p-5 flex flex-col justify-between overflow-y-auto lg:hidden shadow-2xl"
            >
              <div className="space-y-6">
                {/* Header with Title and Close Button */}
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="font-display text-xl font-bold">
                      <span className="bg-gradient-to-r from-aurora-400 to-ember-500 bg-clip-text text-transparent">
                        Yana Shri
                      </span>
                    </h2>
                    <p className="text-xs text-secondary">Carnatic Violin Companion</p>
                  </div>
                  <button
                    onClick={() => setMobileMenuOpen(false)}
                    className="rounded-full p-2 text-muted hover:bg-hover hover:text-primary transition"
                    aria-label="Close menu"
                  >
                    <X size={20} />
                  </button>
                </div>

                {/* Mobile Navigation Links */}
                <nav className="flex flex-col gap-1.5">
                  {visibleLinks.map((link) => {
                    const Icon = link.icon;
                    return (
                      <NavLink
                        key={link.to}
                        to={link.to}
                        end={link.to === "/"}
                        onClick={() => setMobileMenuOpen(false)}
                        className={({ isActive }) =>
                          cn(
                            "flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold transition",
                            isActive
                              ? "bg-accent-light text-accent"
                              : "text-secondary hover:bg-hover hover:text-primary"
                          )
                        }
                      >
                        <Icon size={18} />
                        {link.label}
                      </NavLink>
                    );
                  })}
                </nav>
              </div>

              {/* Drawer Bottom Actions */}
              <div className="space-y-4 pt-6 border-t border-subtle">
                {/* Backend Status in Drawer */}
                <div
                  onClick={() => setShowStatusHelp(!showStatusHelp)}
                  className="flex items-center justify-between p-3 rounded-2xl border border-subtle bg-card text-xs cursor-pointer hover:bg-hover transition"
                >
                  <div className="flex items-center gap-2">
                    <span
                      className={`h-2.5 w-2.5 rounded-full ${
                        online ? "bg-success" : "bg-error animate-pulse"
                      }`}
                    />
                    <span className="text-secondary font-medium">
                      Backend {online ? "Connected" : "Offline"}
                    </span>
                  </div>
                  <HelpCircle size={14} className="text-muted" />
                </div>

                {/* Theme & User Profile */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <ThemeToggle />
                    <span className="text-xs text-muted">Theme</span>
                  </div>
                  {user && (
                    <button
                      onClick={() => {
                        setMobileMenuOpen(false);
                        logout();
                      }}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs text-error hover:bg-error/10 transition"
                    >
                      <LogOut size={14} />
                      <span>Sign Out</span>
                    </button>
                  )}
                </div>

                {user && (
                  <div className="rounded-2xl bg-accent-light/50 p-3 text-xs">
                    <p className="text-muted">Signed in as:</p>
                    <p className="font-semibold text-accent truncate">{user.name || user.username}</p>
                  </div>
                )}
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>

      <div className="flex">
        {/* Desktop Sidebar */}
        {user ? <Sidebar /> : null}

        <main className="flex-1 min-w-0 px-4 py-4 sm:px-6 sm:py-6 lg:px-10 lg:py-8">
          {/* Top Bar */}
          <div className="mb-6 flex items-center justify-between lg:justify-end gap-3">
            {/* Mobile Header (Hamburger + Brand) */}
            <div className="flex items-center gap-3 lg:hidden">
              {user && (
                <button
                  onClick={() => setMobileMenuOpen(true)}
                  className="p-2 rounded-xl border border-subtle bg-card text-primary hover:bg-hover transition"
                  aria-label="Open menu"
                >
                  <Menu size={20} />
                </button>
              )}
              <span className="font-display font-bold text-lg bg-gradient-to-r from-aurora-400 to-ember-500 bg-clip-text text-transparent">
                Yana Shri
              </span>
            </div>

            {/* Right-aligned Header Controls */}
            <div className="flex items-center gap-2 sm:gap-3">
              {user && (
                <div className="hidden sm:flex items-center gap-2 rounded-full border border-subtle bg-card px-3 py-1.5 text-xs">
                  <User size={14} className="text-muted" />
                  <span className="text-secondary max-w-[120px] truncate">{user.name || user.username}</span>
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

              {/* Status Pill */}
              <button
                onClick={() => setShowStatusHelp((prev) => !prev)}
                className="flex items-center gap-2 rounded-full border border-subtle bg-card px-3 py-1.5 text-xs hover:bg-hover transition cursor-pointer"
                title="Click for connection info"
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    online ? "bg-success" : "bg-error animate-pulse"
                  }`}
                />
                <span className="text-secondary font-medium">
                  {online ? "Connected" : "Offline"}
                </span>
                {!online && <HelpCircle size={12} className="text-muted hidden sm:inline" />}
              </button>
            </div>
          </div>

          {/* Backend Offline Explanatory Banner for Mobile & Web Users */}
          <AnimatePresence>
            {!online && showStatusHelp && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                className="mb-6 overflow-hidden rounded-2xl border border-warning/30 bg-warning/10 p-4 text-xs text-primary"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex gap-2">
                    <Info size={16} className="text-warning shrink-0 mt-0.5" />
                    <div className="space-y-1">
                      <p className="font-semibold text-warning">Why does it show "Backend Offline"?</p>
                      <p className="text-secondary leading-relaxed">
                        • <strong>On Mobile (Vercel deployment):</strong> Vercel only hosts the frontend. Because the backend is running locally on your computer, your mobile phone cannot access <code className="bg-card px-1 rounded">127.0.0.1:5000</code> over the internet.
                      </p>
                      <p className="text-secondary leading-relaxed">
                        • <strong>To fix on Mobile:</strong> Deploy the backend to a cloud host (like Render or Railway) with HTTPS, then add <code className="bg-card px-1 rounded">VITE_API_URL=https://your-backend.onrender.com</code> in your Vercel Project Settings &rarr; Environment Variables and redeploy.
                      </p>
                      <p className="text-secondary leading-relaxed">
                        • <strong>For Local Testing:</strong> Ensure <code className="bg-card px-1 rounded">python backend/api.py</code> is running on your computer.
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => setShowStatusHelp(false)}
                    className="p-1 text-muted hover:text-primary transition"
                  >
                    <X size={14} />
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Main Page Content */}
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