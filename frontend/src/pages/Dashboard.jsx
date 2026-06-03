import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { BookOpen, Award, ChevronRight } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { Badge } from "../components/ui/badge.jsx";
import StatCard from "../components/StatCard.jsx";
import { fetchSessions, getProgress, startSession } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import { useNavigate } from "react-router-dom";

const Dashboard = () => {
  const [sessions, setSessions] = useState([]);
  const [adaptive, setAdaptive] = useState(null);
  const [loading, setLoading] = useState(false);
  const [starting, setStarting] = useState(false);
  const [progress, setProgress] = useState(null);
  const { notify } = useToast();
  const navigate = useNavigate();

  const loadSessions = async () => {
    setLoading(true);
    try {
      const data = await fetchSessions();
      const next = data || [];
      setSessions(next);
      if (next.length) {
        const latest = next[next.length - 1];
        setAdaptive(latest.adaptive || null);
      }
    } catch (error) {
      notify("Backend offline");
    } finally {
      setLoading(false);
    }
  };

  const loadProgress = async () => {
    try {
      const data = await getProgress();
      setProgress(data);
    } catch (err) {
      // ignore
    }
  };

  useEffect(() => {
    loadSessions();
    loadProgress();
  }, []);

  const handleStartSession = async () => {
    setStarting(true);
    try {
      await startSession("lesson1");
      notify("Session started");
      navigate("/practice");
    } catch (error) {
      notify("Backend offline");
    } finally {
      setStarting(false);
    }
  };
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-8"
    >
      <section className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-white/60">Welcome back 🎻</p>
          <h2 className="font-display text-4xl font-semibold">
            Master your Carnatic violin journey
          </h2>
          <p className="text-sm text-white/60">
            Yana Shri • Your Carnatic Violin Companion 🎻
          </p>
        </div>
        <div className="flex gap-3">
          <Button variant="secondary" onClick={loadSessions} disabled={loading}>
            {loading ? "Loading..." : "View Practice Log"}
          </Button>
          <Button onClick={handleStartSession} disabled={starting}>
            {starting ? "Starting..." : "Start Session"}
          </Button>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        <StatCard
          label="Accuracy"
          value={sessions.length ? `${sessions[sessions.length - 1].accuracy}%` : "--"}
          detail="Last recorded session"
        />
        <StatCard
          label="Weak Swaras"
          value={
            adaptive?.weak_swaras?.length
              ? adaptive.weak_swaras.map((item) => item.swara).join(", ")
              : "--"
          }
          detail="Focus areas"
        />
        <StatCard
          label="Stability"
          value={adaptive?.stability ? `${Math.round(adaptive.stability * 100)}%` : "--"}
          detail="Avg pitch stability"
        />
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-lg font-semibold">
                <BookOpen className="h-5 w-5 text-aurora-400" /> Course Progress
              </h3>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => navigate("/courses")}
              >
                Open courses <ChevronRight className="ml-1 h-3 w-3" />
              </Button>
            </div>
            {progress ? (
              <div className="space-y-3">
                <div className="flex items-baseline justify-between">
                  <span className="text-sm text-white/60">Completion</span>
                  <span className="text-2xl font-semibold text-aurora-400">
                    {progress.completion_percent}%
                  </span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-white/10">
                  <div
                    className="h-full bg-gradient-to-r from-aurora-400 to-ember-500"
                    style={{ width: `${progress.completion_percent}%` }}
                  />
                </div>
                <p className="text-xs text-white/50">
                  {progress.completed_chapters} of {progress.total_chapters} chapters complete
                </p>
                <div className="space-y-2">
                  {(progress.chapters || []).slice(0, 3).map((chapter) => (
                    <button
                      key={chapter.id}
                      type="button"
                      onClick={() => navigate(`/courses/${chapter.id}`)}
                      className="flex w-full items-center justify-between rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-left text-sm transition hover:border-white/20"
                    >
                      <span className="font-semibold">Ch {chapter.id}: {chapter.title}</span>
                      <span className="text-xs text-white/50">
                        {chapter.completed
                          ? "✓ Done"
                          : chapter.practice_completed
                          ? "🎻"
                          : chapter.quiz_passed
                          ? "📝"
                          : chapter.video_completed
                          ? "🎥"
                          : "·"}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-sm text-white/60">
                Log in to track your course progress.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-3">
            <h3 className="flex items-center gap-2 text-lg font-semibold">
              <Award className="h-5 w-5 text-ember-500" /> Achievements
            </h3>
            {progress?.achievements?.length ? (
              <div className="grid grid-cols-2 gap-2">
                {progress.achievements.map((badge) => (
                  <div
                    key={badge.id}
                    className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 p-3 text-sm"
                  >
                    <span className="text-xl">{badge.icon}</span>
                    <div>
                      <p className="font-semibold">{badge.label}</p>
                      <p className="text-xs text-white/50">{badge.description}</p>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-white/60">
                Complete chapters to unlock badges: 📚 Chapter Master · 🎻 Swara Expert · 🧠 Quiz Champion · 🔥 Consistent Learner.
              </p>
            )}
          </CardContent>
        </Card>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardContent className="space-y-4">
            <h3 className="text-lg font-semibold">Quick Actions</h3>
            <div className="flex flex-wrap gap-3">
              <Button variant="secondary" onClick={() => navigate("/courses")}>
                Browse courses
              </Button>
              <Button variant="secondary" onClick={() => navigate("/analysis")}>
                Upload Practice
              </Button>
              <Button variant="secondary" onClick={() => navigate("/chatbot")}>
                Open Chatbot
              </Button>
              <Button variant="secondary" onClick={() => navigate("/practice")}>
                Start Real-time Mode
              </Button>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="space-y-3">
            <h3 className="text-lg font-semibold">Recommendations</h3>
            <div className="space-y-2 text-sm text-white/60">
              {(adaptive?.recommendations || [
                "Keep practicing slow bowing for clarity.",
                "Use raga mode to stay within swara boundaries.",
              ]).map((item, index) => (
                <p key={`${item}-${index}`}>{item}</p>
              ))}
            </div>
            <div className="flex items-center gap-3">
              <div className="h-2 w-2 rounded-full bg-aurora-400" />
              <span className="text-xs text-white/70">Adaptive coaching enabled</span>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="space-y-4">
            <h3 className="text-lg font-semibold">Practice Log</h3>
            <div className="space-y-3 text-sm text-white/70">
              {sessions.length === 0 ? (
                <p>No sessions recorded yet.</p>
              ) : (
                sessions
                  .slice()
                  .reverse()
                  .slice(0, 5)
                  .map((session) => (
                    <div
                      key={session.session_id}
                      className="flex items-center justify-between rounded-2xl border border-white/10 bg-white/5 px-4 py-3"
                    >
                      <div>
                        <p className="font-semibold">{session.lesson}</p>
                        <p className="text-xs text-white/50">
                          {new Date(session.start_time).toLocaleString()}
                        </p>
                      </div>
                      <div className="text-right">
                        <p>{session.accuracy}%</p>
                        <p className="text-xs text-white/50">
                          {session.duration_seconds ?? 0}s
                        </p>
                      </div>
                    </div>
                  ))
              )}
            </div>
          </CardContent>
        </Card>
      </section>
    </motion.div>
  );
};

export default Dashboard;
