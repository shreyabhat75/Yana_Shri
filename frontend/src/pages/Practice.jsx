import { useState } from "react";
import { motion } from "framer-motion";
import { Mic } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { practiceStep, saveSession, startSession } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import AnimatedWave from "../components/AnimatedWave.jsx";

const statusMap = {
  Correct: "success",
  "Too Sharp": "warning",
  "Too Flat": "danger",
};

const Practice = () => {
  const [listening, setListening] = useState(false);
  const [feedback, setFeedback] = useState("Awaiting input");
  const [target, setTarget] = useState("Sa");
  const [progress, setProgress] = useState({ current: 0, total: 5 });
  const [sessionActive, setSessionActive] = useState(false);
  const [lesson, setLesson] = useState(["Sa", "Ri", "Ga", "Ma", "Pa"]);
  const { notify } = useToast();

  const handleStartSession = async () => {
    try {
      const data = await startSession("lesson1");
      setLesson(data.swaras || lesson);
      setTarget(data.swaras ? data.swaras[0] : "Sa");
      setProgress({ current: 0, total: data.swaras?.length || 5 });
      setSessionActive(true);
      notify("Session started");
    } catch (error) {
      notify("Backend offline");
    }
  };

  const handleStep = async () => {
    setListening(true);
    try {
      const data = await practiceStep();
      setFeedback(data.feedback || "Awaiting input");
      setTarget(data.target || target);
      if (data.correct) {
        const nextIndex = data.current_index + 1;
        if (nextIndex < (data.total || lesson.length)) {
          setTarget(lesson[nextIndex] || target);
        }
        setProgress({ current: nextIndex, total: data.total || lesson.length });
      }
    } catch (error) {
      setFeedback("Backend offline");
    } finally {
      setListening(false);
    }
  };

  const handleEndSession = async () => {
    try {
      await saveSession();
      setSessionActive(false);
      notify("Session saved");
    } catch (error) {
      notify("Failed to save session");
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-8"
    >
      <section className="flex flex-col gap-4">
        <h2 className="font-display text-3xl font-semibold">Real-time Practice</h2>
        <p className="text-white/60">
          Follow the prompt and keep the pitch steady while the system evaluates
          your swara accuracy.
        </p>
      </section>

      <Card>
        <CardContent className="flex flex-col items-center gap-6 text-center">
          <p className="text-sm text-white/60">Play:</p>
          <h1 className="font-display text-6xl font-semibold">{target}</h1>
          <Badge variant={statusMap[feedback] || "neutral"}>{feedback}</Badge>
          <div className="text-xs text-white/50">
            Step {Math.min(progress.current + 1, progress.total)} of {progress.total}
          </div>
          <div className="flex items-center gap-3 rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
            <Mic className="text-aurora-400" />
            {listening ? <AnimatedWave /> : <span>Microphone idle</span>}
          </div>
          <div className="flex flex-wrap gap-3">
            {!sessionActive ? (
              <Button size="lg" onClick={handleStartSession}>
                Start Session
              </Button>
            ) : (
              <>
                <Button size="lg" onClick={handleStep} disabled={listening}>
                  {listening ? "Listening..." : "Check Swara"}
                </Button>
                <Button variant="secondary" size="lg" onClick={handleEndSession}>
                  End Session
                </Button>
              </>
            )}
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
};

export default Practice;
