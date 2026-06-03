import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Mic, Music, RefreshCw, X } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { practiceStep, saveSession, startSession } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import useCalibration from "../hooks/useCalibration.js";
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
  const [confidence, setConfidence] = useState(null);
  const [stability, setStability] = useState(null);
  const [retries, setRetries] = useState(0);
  const [threshold, setThreshold] = useState(0.62);
  const [longNote, setLongNote] = useState(false);
  const [calibOpen, setCalibOpen] = useState(false);
  const [calibResult, setCalibResult] = useState(null);
  const calibration = useCalibration();
  const { notify } = useToast();

  useEffect(() => {
    if (calibration.error) {
      notify(calibration.error);
    }
  }, [calibration.error, notify]);

  const handleStartSession = async () => {
    try {
      const data = await startSession("lesson1");
      setLesson(data.swaras || lesson);
      setTarget(data.swaras ? data.swaras[0] : "Sa");
      setProgress({ current: 0, total: data.swaras?.length || 5 });
      setConfidence(null);
      setStability(null);
      setRetries(0);
      setSessionActive(true);
      notify("Session started");
    } catch (error) {
      notify("Backend offline");
    }
  };

  const handleStep = async () => {
    setListening(true);
    try {
      const data = await practiceStep({
        retries,
        duration: longNote ? 3.0 : 2.0,
        sa: calibration.saFreq ?? undefined,
      });
      setFeedback(data.feedback || "Awaiting input");
      setTarget(data.target || target);
      setConfidence(typeof data.confidence === "number" ? data.confidence : null);
      setStability(typeof data.stability_score === "number" ? data.stability_score : null);
      setThreshold(data.threshold ?? threshold);
      if (data.correct) {
        const nextIndex = data.current_index + 1;
        if (nextIndex < (data.total || lesson.length)) {
          setTarget(lesson[nextIndex] || target);
        }
        setProgress({ current: nextIndex, total: data.total || lesson.length });
        setRetries(0);
      } else {
        setRetries((prev) => prev + 1);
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

  const openCalibration = () => {
    setCalibResult(null);
    setCalibOpen(true);
  };

  const runCalibration = async () => {
    try {
      const result = await calibration.calibrate(3.0);
      setCalibResult(result);
    } catch (err) {
      setCalibResult({ fallback: true, reason: "error" });
    }
  };

  const confirmCalibration = async () => {
    if (!calibResult || calibResult.fallback) return;
    await calibration.confirm(calibResult);
    setCalibOpen(false);
    notify(`Sa calibrated to ${calibResult.sa_freq.toFixed(1)} Hz (${calibResult.note_name || "n/a"})`);
  };

  const resetCalibration = () => {
    calibration.reset();
    setCalibOpen(false);
    notify("Reverted to default Sa (220 Hz)");
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-6"
    >
      <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h2 className="font-display text-3xl font-semibold">Real-time Practice</h2>
          <p className="text-white/60">
            Follow the prompt and keep the pitch steady while the system evaluates
            your swara accuracy.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={calibration.isCalibrated ? "success" : "neutral"}>
            {calibration.isCalibrated
              ? `Sa: ${calibration.saFreq.toFixed(1)} Hz${calibration.meta?.note_name ? ` (${calibration.meta.note_name})` : ""}`
              : "Sa: 220.0 Hz (default)"}
          </Badge>
          <Button variant="secondary" size="sm" onClick={openCalibration}>
            <Music className="mr-1 h-4 w-4" /> Calibrate Sa
          </Button>
          {calibration.isCalibrated && (
            <Button variant="ghost" size="sm" onClick={resetCalibration}>
              Reset
            </Button>
          )}
        </div>
      </section>

      <Card>
        <CardContent className="flex flex-col items-center gap-6 text-center">
          <p className="text-sm text-white/60">Play:</p>
          <h1 className="font-display text-6xl font-semibold">{target}</h1>
          <Badge variant={statusMap[feedback] || "neutral"}>{feedback}</Badge>
          <div className="flex flex-wrap items-center justify-center gap-3 text-xs text-white/50">
            <span>
              Step {Math.min(progress.current + 1, progress.total)} of {progress.total}
            </span>
            <span>Retry: {retries}</span>
            <span>
              Confidence: {confidence !== null ? `${Math.round(confidence * 100)}%` : "--"}
            </span>
            <span>
              Stability: {stability !== null ? `${Math.round(stability * 100)}%` : "--"}
            </span>
            <span>Threshold: {Math.round(threshold * 100)}%</span>
          </div>
          <label className="flex items-center gap-2 text-xs text-white/60">
            <input
              type="checkbox"
              checked={longNote}
              onChange={(event) => setLongNote(event.target.checked)}
              className="h-4 w-4 rounded border-white/20 bg-white/5"
            />
            Long-note mode (3s capture, better for sustained gamakas)
          </label>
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

      <AnimatePresence>
        {calibOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-night-950/80 p-4"
            onClick={() => setCalibOpen(false)}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              onClick={(event) => event.stopPropagation()}
              className="w-full max-w-md rounded-3xl border border-white/10 bg-night-900 p-6 shadow-2xl"
            >
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-display text-2xl font-semibold">Calibrate Sa</h3>
                  <p className="mt-1 text-sm text-white/60">
                    Play or hum a steady <span className="font-semibold text-white">Sa</span> for 3 seconds.
                    The system will detect the tonic and use it for all swara mapping.
                  </p>
                </div>
                <button
                  onClick={() => setCalibOpen(false)}
                  className="rounded-full p-1 text-white/60 hover:bg-white/5"
                  aria-label="Close"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="mt-6 space-y-4">
                {!calibResult && (
                  <div className="flex flex-col items-center gap-4 rounded-2xl border border-white/10 bg-white/5 p-6 text-center">
                    <Mic className="h-8 w-8 text-aurora-400" />
                    <p className="text-sm text-white/60">
                      When you press <span className="font-semibold text-white">Record</span>,
                      we'll capture 3 seconds of audio and detect the fundamental.
                    </p>
                    <Button onClick={runCalibration} disabled={calibration.isCalibrating}>
                      {calibration.isCalibrating ? "Listening..." : "Record 3 seconds"}
                    </Button>
                  </div>
                )}

                {calibResult && calibResult.fallback && (
                  <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm">
                    <p className="font-semibold text-rose-300">No clear Sa detected</p>
                    <p className="mt-1 text-white/70">
                      {calibResult.reason === "silent"
                        ? "We didn't hear anything. Move closer to the mic and try again."
                        : calibResult.reason === "no_pitch"
                        ? "We couldn't extract a steady pitch. Try a clearer, sustained tone."
                        : "Something went wrong. Please retry."}
                    </p>
                    <div className="mt-3 flex justify-end gap-2">
                      <Button size="sm" variant="ghost" onClick={() => setCalibResult(null)}>
                        <RefreshCw className="mr-1 h-3 w-3" /> Try again
                      </Button>
                    </div>
                  </div>
                )}

                {calibResult && !calibResult.fallback && (
                  <div className="space-y-3 rounded-2xl border border-white/10 bg-white/5 p-4">
                    <div className="flex items-baseline justify-between">
                      <span className="text-sm text-white/60">Detected</span>
                      <span className="text-2xl font-semibold">
                        {calibResult.sa_freq.toFixed(1)} Hz
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between text-sm">
                      <span className="text-white/60">Closest note</span>
                      <span>{calibResult.note_name || "--"}</span>
                    </div>
                    <div className="flex items-baseline justify-between text-sm">
                      <span className="text-white/60">Stability</span>
                      <span>
                        {calibResult.stability !== undefined
                          ? `${Math.round(calibResult.stability * 100)}%`
                          : "--"}
                      </span>
                    </div>
                    <div className="flex items-baseline justify-between text-sm">
                      <span className="text-white/60">Frames analyzed</span>
                      <span>
                        {calibResult.valid_frames}/{calibResult.total_frames}
                      </span>
                    </div>
                    {calibResult.low_stability && (
                      <p className="rounded-lg bg-amber-500/10 px-3 py-2 text-xs text-amber-300">
                        The note wavers a bit. Hold the bow more steadily for a cleaner calibration.
                      </p>
                    )}
                    <div className="mt-2 flex justify-end gap-2">
                      <Button size="sm" variant="ghost" onClick={() => setCalibResult(null)}>
                        <RefreshCw className="mr-1 h-3 w-3" /> Re-record
                      </Button>
                      <Button size="sm" onClick={confirmCalibration}>
                        Use this Sa
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
};

export default Practice;
