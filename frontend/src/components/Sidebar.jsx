import { NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { LayoutDashboard, Radar, Music4, MessageCircle, UploadCloud, Sparkles, BookOpen, ShieldCheck, LogOut } from "lucide-react";
import { cn } from "../lib/utils";

export const navLinks = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/courses", label: "Courses", icon: BookOpen },
  { to: "/practice", label: "Practice", icon: Music4 },
  { to: "/analysis", label: "Analysis", icon: Radar },
  { to: "/upload-lesson", label: "Upload Lesson", icon: UploadCloud, adminOnly: true },
  { to: "/raga", label: "Raga Mode", icon: Sparkles },
  { to: "/chatbot", label: "Chatbot", icon: MessageCircle },
  { to: "/admin/courses", label: "Admin", icon: ShieldCheck, adminOnly: true },
];

const Sidebar = ({ onNavigate }) => {
  const { user, logout, isAdmin } = useAuth();
  const visibleLinks = navLinks.filter((link) => !link.adminOnly || isAdmin);

  return (
    <aside className="sticky top-0 h-dvh hidden lg:flex w-60 xl:w-72 shrink-0 flex-col gap-6 border-r border-subtle bg-sidebar p-6 overflow-y-auto z-20">
      <div className="rounded-3xl border border-subtle bg-card p-5">
        <p className="text-sm text-secondary">Your Carnatic Violin Companion</p>
        <h1 className="font-display text-2xl font-semibold text-primary">
          <span className="bg-gradient-to-r from-aurora-400 to-ember-500 bg-clip-text text-transparent">
            Yana Shri
          </span>
        </h1>
      </div>
      <nav className="flex flex-1 flex-col gap-2">
        {visibleLinks.map((link) => {
          const Icon = link.icon;
          return (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.to === "/"}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold transition",
                  isActive
                    ? "bg-accent-light text-accent"
                    : "text-secondary hover:bg-hover"
                )
              }
            >
              <Icon size={18} />
              {link.label}
            </NavLink>
          );
        })}
      </nav>
      {user && (
        <div className="rounded-3xl bg-accent-light p-4 text-sm">
          <p className="font-semibold text-accent [overflow-wrap:anywhere]">{user.name || user.username}</p>
          <button
            onClick={logout}
            className="mt-2 flex items-center gap-2 text-secondary hover:text-primary transition"
          >
            <LogOut size={14} /> Sign Out
          </button>
        </div>
      )}
    </aside>
  );
};

export default Sidebar;