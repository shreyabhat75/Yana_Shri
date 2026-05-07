import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import StatCard from "../components/StatCard.jsx";
import { fetchSessions, startSession } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import { useNavigate } from "react-router-dom";

const Dashboard = () => {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [starting, setStarting] = useState(false);
  const { notify } = useToast();
  const navigate = useNavigate();

  const loadSessions = async () => {
    setLoading(true);
    try {
      const data = await fetchSessions();
      setSessions(data || []);
    } catch (error) {
      notify("Backend offline");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSessions();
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
        <StatCard label="Accuracy" value="92%" detail="+4% from last week" />
        <StatCard label="Last Session" value="18 min" detail="Yesterday, 8:30 PM" />
        <StatCard label="Progress" value="Lesson 3" detail="5 lessons completed" />
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardContent className="space-y-4">
            <h3 className="text-lg font-semibold">Quick Actions</h3>
            <div className="flex flex-wrap gap-3">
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
            <h3 className="text-lg font-semibold">Weekly Highlights</h3>
            <p className="text-sm text-white/60">
              You maintained a consistent tempo and improved intonation on Ma
              and Pa. Keep refining your bow pressure for even smoother tone.
            </p>
            <div className="flex items-center gap-3">
              <div className="h-2 w-2 rounded-full bg-aurora-400" />
              <span className="text-xs text-white/70">12 sessions this month</span>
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
