import { NavLink } from "react-router-dom";
import { LayoutDashboard, Radar, Music4, MessageCircle, UploadCloud, Sparkles, BookOpen, ShieldCheck } from "lucide-react";
import { cn } from "../lib/utils";

const links = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/courses", label: "Courses", icon: BookOpen },
  { to: "/practice", label: "Practice", icon: Music4 },
  { to: "/analysis", label: "Analysis", icon: Radar },
  { to: "/upload-lesson", label: "Upload Lesson", icon: UploadCloud },
  { to: "/raga", label: "Raga Mode", icon: Sparkles },
  { to: "/chatbot", label: "Chatbot", icon: MessageCircle },
  { to: "/admin/courses", label: "Admin", icon: ShieldCheck },
];

const Sidebar = () => {
  return (
    <aside className="hidden lg:flex w-72 flex-col gap-6 border-r border-white/10 bg-night-900/60 p-6">
      <div className="rounded-3xl border border-white/10 bg-white/5 p-5">
        <p className="text-sm text-white/60">Your Carnatic Violin Companion 🎻</p>
        <h1 className="font-display text-2xl font-semibold">
          <span className="bg-gradient-to-r from-aurora-400 to-ember-500 bg-clip-text text-transparent">
            Yana Shri
          </span>
        </h1>
      </div>
      <nav className="flex flex-1 flex-col gap-2">
        {links.map((link) => {
          const Icon = link.icon;
          return (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.to === "/"}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold transition",
                  isActive
                    ? "bg-aurora-500/15 text-aurora-400"
                    : "text-white/70 hover:bg-white/5"
                )
              }
            >
              <Icon size={18} />
              {link.label}
            </NavLink>
          );
        })}
      </nav>
      <div className="rounded-3xl bg-gradient-to-br from-aurora-500/30 to-transparent p-5 text-sm">
        <p className="font-semibold">Tip of the day</p>
        <p className="text-white/70">
          Focus on clean bow changes to stabilize pitch.
        </p>
      </div>
    </aside>
  );
};

export default Sidebar;
