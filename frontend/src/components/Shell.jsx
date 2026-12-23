import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import Modal from "./Modal.jsx";
import { NavLink, useLocation } from "react-router-dom";
import Sidebar, { navLinks } from "./Sidebar.jsx";
import ThemeToggle from "./ThemeToggle.jsx";
import { ConnectionContext, useConnection } from "../hooks/useConnection";
import { useAuth } from "../contexts/AuthContext";
import { LogOut, User, Menu, X, RefreshCw } from "lucide-react";
import { cn } from "../lib/utils";

const Shell = ({ children }) => {
  const { status, retry } = useConnection();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { user, logout, isAdmin } = useAuth();

  const { pathname } = useLocation();

  useEffect(() => {
    setMobileMenuOpen(false);
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [pathname]);

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 1024px)");
    const closeOnDesktop = () => {
      if (desktop.matches) setMobileMenuOpen(false);
    };
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, []);

  const visibleLinks = navLinks.filter((link) => !link.adminOnly || isAdmin);

  return (
    <div className="min-h-screen transition-colors duration-300 bg-background text-primary">
      {mobileMenuOpen && user && (
        <Modal drawer label="Main menu" onDismiss={() => setMobileMenuOpen(false)}>
          <div className="flex flex-col justify-between gap-6">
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

            <div className="flex items-center justify-between gap-2 border-t border-subtle pt-4">
              <p className="min-w-0 truncate text-sm font-semibold text-accent">{user.name || user.username}</p>
              <button
                onClick={() => {
                  setMobileMenuOpen(false);
                  logout();
                }}
                className="flex shrink-0 items-center gap-1.5 px-3 py-1.5 rounded-full text-xs text-error hover:bg-error/10 transition"
              >
                <LogOut size={14} />
                <span>Sign Out</span>
              </button>
            </div>
          </div>
        </Modal>
      )}

      <div className="flex">
        {/* Desktop Sidebar */}
        {user ? <Sidebar /> : null}

        <main className="app-main flex-1 min-w-0">
          {/* Top Bar */}
          <div className="mb-4 flex items-center justify-between gap-1 sm:mb-6 sm:gap-3 lg:justify-end">
            {/* Mobile Header (Hamburger + Brand) */}
            <div className="flex min-w-0 items-center gap-1.5 sm:gap-3 lg:hidden">
              {user && (
                <button
                  onClick={() => setMobileMenuOpen(true)}
                  className="p-2 rounded-xl border border-subtle bg-card text-primary hover:bg-hover transition"
                  aria-label="Open menu"
                  aria-haspopup="dialog"
                  aria-expanded={mobileMenuOpen}
                >
                  <Menu size={20} />
                </button>
              )}
              <span className="whitespace-nowrap font-display font-bold text-base sm:text-lg bg-gradient-to-r from-aurora-400 to-ember-500 bg-clip-text text-transparent">
                Yana Shri
              </span>
            </div>

            {/* Right-aligned Header Controls */}
            <div className="flex shrink-0 items-center gap-1 sm:gap-3">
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

              <div role="status" aria-live="polite" className="text-xs font-medium text-secondary">
                {status === "offline" ? (
                  <button
                    onClick={retry}
                    title="Retry connection"
                    aria-label="Offline. Retry connection"
                    className="flex items-center gap-1.5 rounded-full border border-subtle bg-card px-2 py-1.5 hover:bg-hover sm:px-3"
                  >
                    <RefreshCw size={13} className="text-error" aria-hidden /> Offline
                  </button>
                ) : (
                  <span className="flex items-center gap-1.5 rounded-full border border-subtle bg-card px-2 py-1.5 sm:px-3">
                    <span className={cn("h-2 w-2 rounded-full", status === "connected" ? "bg-success" : "bg-accent motion-safe:animate-pulse")} />
                    {status === "connected" ? "Connected" : "Connecting"}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Main Page Content */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.3 }}
          >
            <ConnectionContext.Provider value={status}>{children}</ConnectionContext.Provider>
          </motion.div>
        </main>
      </div>
    </div>
  );
};

export default Shell;