import { useContext, useEffect, useState } from "react";
import { ConnectionContext } from "../hooks/useConnection";
import { motion } from "framer-motion";
import { BookOpen, Award, ChevronRight } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { Badge } from "../components/ui/badge.jsx";
import StatCard from "../components/StatCard.jsx";
import { fetchSessions, getCachedProgress, getProgress, startSession } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import { useNavigate } from "react-router-dom";

const Dashboard = () => {
  const [sessions, setSessions] = useState([]);
  const [adaptive, setAdaptive] = useState(null);
  const status = useContext(ConnectionContext);
  const [loading, setLoading] = useState(false);
  const [sessionError, setSessionError] = useState(false);
  const [starting, setStarting] = useState(false);
  const [progress, setProgress] = useState(getCachedProgress);
  const { notify } = useToast();
  const navigate = useNavigate();

  const loadSessions = async () => {
    setLoading(true);
    setSessionError(false);
    try {
      const data = await fetchSessions();
      const next = data || [];
      setSessions(next);
      if (next.length) {
        const latest = next[0];
        setAdaptive(latest.adaptive || null);
      }
    } catch (error) {
      setSessionError(true);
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
    if (status !== "connected") return;
    loadSessions();
    loadProgress();
  }, [status]);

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
      className="space-y-5 sm:space-y-8"
    >
      <section className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
        <div>
          <p className="text-secondary">Welcome back 🎻</p>
          <h2 className="font-display text-4xl font-semibold">
            Master your Carnatic violin journey
          </h2>
          <p className="text-sm text-secondary">
            Yana Shri • Your Carnatic Violin Companion
          </p>
        </div>
        <div className="grid grid-cols-2 gap-2 sm:flex sm:shrink-0 sm:gap-3">
          <Button variant="secondary" onClick={loadSessions} disabled={loading}>
            {loading ? "Loading..." : <>Refresh<span className="hidden sm:inline"> Practice Log</span></>}
          </Button>
          <Button onClick={handleStartSession} disabled={starting}>
            {starting ? "Starting..." : "Start Session"}
          </Button>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-3 sm:gap-4">
        <StatCard
          label="Accuracy"
          value={
            sessions.length && sessions[0].accuracy != null
              ? `${Math.round(sessions[0].accuracy)}%`
              : "--"
          }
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
          value={
            adaptive?.stability != null
              ? `${Math.round(adaptive.stability * 100)}%`
              : sessions[0]?.stability_score != null
              ? `${Math.round(sessions[0].stability_score * 100)}%`
              : "--"
          }
          detail="Avg pitch stability"
        />
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="flex items-center gap-2 text-lg font-semibold">
                <BookOpen className="h-5 w-5 text-accent" /> Course Progress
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
                  <span className="text-sm text-secondary">Chapter completion</span>
                  <span className="text-2xl font-semibold text-accent">
                    {progress.completion_percent}%
                  </span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-hover">
                  <div
                    className="h-full bg-gradient-to-r from-aurora-400 to-ember-500"
                    style={{ width: `${progress.completion_percent}%` }}
                  />
                </div>
                <p className="text-xs text-muted">
                  {progress.completed_chapters} of {progress.total_chapters} chapters complete
                </p>
                <div className="space-y-2">
                  {(progress.chapters || []).slice(0, 3).map((chapter) => (
                    <button
                      key={chapter.id}
                      type="button"
                      disabled={chapter.unlocked === false}
                      onClick={() => navigate(`/courses/${chapter.id}`)}
                      className="flex w-full items-center justify-between gap-2 rounded-xl border border-subtle bg-card px-3 py-2 text-left text-sm transition hover:border-hover"
                    >
                      <span className="font-semibold">Ch {chapter.id}: {chapter.title}</span>
                      <span className="shrink-0 text-right text-xs text-muted">
                        {chapter.completed ? "Completed"
                          : chapter.quiz_passed ? <>Quiz passed {chapter.quiz_score}%<br />Practice pending</>
                          : chapter.quiz_score != null ? <>Quiz {chapter.quiz_score}%<br />Retry quiz</>
                          : chapter.video_completed ? "Quiz pending"
                          : chapter.unlocked ? "Start lesson" : "Locked"}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-sm text-secondary">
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
                    className="flex items-center gap-2 rounded-xl border border-subtle bg-card p-3 text-sm"
                  >
                    <span className="text-xl">{badge.icon}</span>
                    <div>
                      <p className="font-semibold">{badge.label}</p>
                      <p className="text-xs text-muted">{badge.description}</p>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-secondary">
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
            <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:gap-3">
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
            <div className="space-y-2 text-sm text-secondary">
              {(adaptive?.recommendations || [
                "Keep practicing slow bowing for clarity.",
                "Use raga mode to stay within swara boundaries.",
              ]).map((item, index) => (
                <p key={`${item}-${index}`}>{item}</p>
              ))}
            </div>
            <div className="flex items-center gap-3">
              <div className="h-2 w-2 rounded-full bg-accent" />
              <span className="text-xs text-secondary">Adaptive coaching enabled</span>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="space-y-4">
            <h3 className="text-lg font-semibold">Practice Log</h3>
            <div className="space-y-3 text-sm text-secondary">
              {sessions.length === 0 ? (
                <p>{loading || status === "connecting" ? "Loading practice log…"
                  : status === "offline" ? "Your practice log will load when you reconnect."
                  : sessionError ? "Couldn’t load your practice log. Tap Refresh to try again."
                  : "No sessions recorded yet."}</p>
              ) : (
                sessions
                  .slice()
                  .reverse()
                  .slice(0, 5)
                  .map((session) => (
                    <div
                      key={session.session_id}
                      className="flex items-center justify-between gap-2 rounded-2xl border border-subtle bg-card px-4 py-3"
                    >
                      <div>
                        <p className="font-semibold">{session.lesson}</p>
                        <p className="text-xs text-muted">
                          {new Date(session.start_time).toLocaleString()}
                        </p>
                      </div>
                      <div className="shrink-0 text-right">
                        <p>{session.accuracy}%</p>
                        <p className="text-xs text-muted">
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
