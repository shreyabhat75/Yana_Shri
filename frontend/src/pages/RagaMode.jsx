import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Music, RefreshCw, Play, Mic, X } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { fetchRagas, ragaPractice, getReferenceToneUrl, saveSession } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import useCalibration from "../hooks/useCalibration.js";
import AnimatedWave from "../components/AnimatedWave.jsx";

const statusMap = {
  Correct: "success",
  "Too Sharp": "warning",
  "Too Flat": "danger",
  "No sound detected": "danger",
};

const RagaMode = () => {
  const [ragas, setRagas] = useState({});
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [sessionActive, setSessionActive] = useState(false);
  const [feedback, setFeedback] = useState("Select a raga to begin.");
  const [guidance, setGuidance] = useState("");
  const [detected, setDetected] = useState("--");
  const [stability, setStability] = useState(null);
  const [confidence, setConfidence] = useState(null);
  const [target, setTarget] = useState("--");
  const [progress, setProgress] = useState({ current: 0, total: 0 });
  const [retries, setRetries] = useState(0);
  const [finished, setFinished] = useState(false);
  const calibration = useCalibration();
  const { notify } = useToast();

  useEffect(() => {
    const load = async () => {
      try {
        const data = await fetchRagas();
        setRagas(data || {});
        const first = Object.keys(data || {})[0];
        if (first) {
          setSelected(first);
        }
      } catch (error) {
        notify("Backend offline");
      }
    };
    load();
  }, []);

  useEffect(() => {
    if (calibration.error) {
      notify(calibration.error);
    }
  }, [calibration.error, notify]);

  const ragaInfo = useMemo(() => ragas[selected] || {}, [ragas, selected]);
  const exercise = useMemo(() => ragaInfo.swaras || [], [ragaInfo]);
  const variants = useMemo(() => ragaInfo.variants || [], [ragaInfo]);

  const labelFor = (swara) => {
    const index = exercise.indexOf(swara);
    return index >= 0 && variants[index] ? variants[index] : swara;
  };

  const playReference = (swara) => {
    if (!swara) return;
    const url = getReferenceToneUrl(labelFor(swara), calibration.saFreq || 220);
    new Audio(url).play();
  };

  const resetSession = () => {
    setSessionId(null);
    setSessionActive(false);
    setFeedback("Select a raga to begin.");
    setGuidance("");
    setDetected("--");
    setStability(null);
    setConfidence(null);
    setTarget("--");
    setProgress({ current: 0, total: 0 });
    setRetries(0);
    setFinished(false);
  };

  const handleStartSession = () => {
    if (!selected || exercise.length === 0) {
      notify("Pick a raga first");
      return;
    }
    setSessionId(null);
    setSessionActive(true);
    setFinished(false);
    setRetries(0);
    setTarget(exercise[0]);
    setProgress({ current: 0, total: exercise.length });
    setFeedback("Awaiting input");
    setGuidance("Listen to the reference tone, then play the swara on your violin.");
    setDetected("--");
    setStability(null);
    setConfidence(null);
    notify(`Session started — ${selected}`);
    playReference(exercise[0]);
  };

  const handleStep = async () => {
    if (!sessionActive || !selected) return;
    setLoading(true);
    setGuidance("");
    try {
      const data = await ragaPractice({
        raga: selected,
        exercise,
        sa: calibration.saFreq ?? undefined,
        ...(sessionId ? { session_id: sessionId } : {}),
      });
      setSessionId(data.session_id);
      setFeedback(data.feedback || "Awaiting input");
      setGuidance(data.guidance || "");
      setDetected(data.detected || "--");
      setStability(typeof data.stability_score === "number" ? data.stability_score : null);
      setConfidence(typeof data.confidence === "number" ? data.confidence : null);
      if (data.target) {
        setTarget(data.target);
      }

      const accepted = data.accepted ?? data.correct;
      const total = data.total || exercise.length;
      const isFinished = !!data.finished;

      if (accepted && !isFinished) {
        const nextIndex = typeof data.next_index === "number" ? data.next_index : data.current_index + 1;
        const nextTarget = data.next_target || exercise[nextIndex] || null;
        if (nextTarget) {
          setTarget(nextTarget);
          playReference(nextTarget);
        }
        setProgress({ current: nextIndex, total });
        setRetries(0);
      } else if (isFinished) {
        setProgress({ current: total, total });
        setFeedback("Raga complete");
        setGuidance("You played every swara of this raga. Reset to practice again.");
        setRetries(0);
        setFinished(true);
      } else {
        setRetries((prev) => prev + 1);
        if (typeof data.current_index === "number") {
          setProgress({ current: data.current_index, total });
        }
      }
    } catch (error) {
      const msg = error?.response?.data?.error;
      if (error?.response?.status === 400 && msg) {
        // Session expired or backend restarted — recreate on next attempt
        setSessionId(null);
        setGuidance(msg);
        setFeedback("Session expired — press Check Swara to continue.");
      } else if (msg?.includes("Audio capture")) {
        setFeedback("Mic error");
        setGuidance("The server could not access the microphone. Ensure the server has mic permissions.");
      } else {
        setFeedback("Backend offline");
        setGuidance("Make sure the Flask server is running on port 5000.");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleEndSession = async () => {
    try {
      await saveSession();
      resetSession();
      notify("Session saved");
    } catch (error) {
      notify("Failed to save session");
    }
  };

  const targetLabel = target === "--" ? "--" : labelFor(target);
  const arohanaShown = ragaInfo.arohana_labeled || ragaInfo.arohana || "--";
  const avarohanaShown = ragaInfo.avarohana_labeled || ragaInfo.avarohana || "--";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-6"
    >
      <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h2 className="font-display text-3xl font-semibold">Raga Mode</h2>
          <p className="text-secondary">
            Listen to the reference swara, play it back on your violin, and advance
            only when you are in tune — constrained to this raga's swaras.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={calibration.isCalibrated ? "success" : "neutral"}>
            {calibration.isCalibrated
              ? `Sa: ${calibration.saFreq.toFixed(1)} Hz${calibration.meta?.note_name ? ` (${calibration.meta.note_name})` : ""}`
              : "Sa: 220.0 Hz (default)"}
          </Badge>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => notify("Use Practice > Calibrate Sa to set your tonic.")}
          >
            <Music className="mr-1 h-4 w-4" /> About Sa
          </Button>
        </div>
      </section>

      <Card>
        <CardContent className="grid gap-4 lg:grid-cols-[1.1fr_1fr]">
          <div className="space-y-3">
            <label className="text-sm text-secondary">Select Raga</label>
            <select
              value={selected}
              onChange={(event) => {
                setSelected(event.target.value);
                resetSession();
              }}
              className="w-full rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary"
            >
              {Object.keys(ragas).map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            <div className="flex flex-wrap gap-2">
              {exercise.map((swara, index) => (
                <Badge
                  key={`${selected}-${swara}`}
                  variant={target === swara ? "success" : "neutral"}
                >
                  {variants[index] || swara}
                </Badge>
              ))}
            </div>
            <div className="space-y-1 text-sm">
              <p className="text-secondary">Raga type</p>
              <p className="text-lg font-semibold text-primary">{ragaInfo.type || "--"}</p>
              <p className="text-muted">Arohanam: {arohanaShown}</p>
              <p className="text-muted">Avarohanam: {avarohanaShown}</p>
            </div>
          </div>
          <div className="flex flex-col justify-between gap-3 rounded-2xl border border-subtle bg-hover p-4">
            {!sessionActive ? (
              <div className="space-y-3">
                <p className="text-sm text-secondary">
                  Start a guided session: the app plays each swara's reference tone,
                  you play it back, and you move on only when the pitch is accepted.
                </p>
                <Button onClick={handleStartSession} disabled={loading} size="lg" className="w-full">
                  Start Session
                </Button>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-secondary">Target Swara</span>
                  <span className="text-2xl font-semibold text-primary">{targetLabel}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-secondary">Progress</span>
                  <span className="text-primary">
                    {progress.current} / {progress.total}
                  </span>
                </div>
                <div className="h-2 bg-card rounded-full overflow-hidden">
                  <div
                    className="h-full bg-accent transition-all"
                    style={{ width: progress.total > 0 ? `${(progress.current / progress.total) * 100}%` : "0%" }}
                  />
                </div>
                <div className="flex items-center justify-between text-xs text-muted">
                  <span>Retry: {retries}</span>
                  <span>
                    Confidence: {confidence !== null ? `${Math.round(confidence * 100)}%` : "--"}
                  </span>
                  <span>
                    Stability: {stability !== null ? `${Math.round(stability * 100)}%` : "--"}
                  </span>
                </div>
                {loading && (
                  <div className="flex items-center gap-3 rounded-2xl border border-subtle bg-card px-4 py-3">
                    <Mic className="h-4 w-4 text-accent" />
                    <AnimatedWave />
                    <span className="text-xs text-secondary">Listening — play {targetLabel}...</span>
                  </div>
                )}
                <div className="flex flex-wrap gap-2">
                  <Button
                    onClick={() => playReference(target)}
                    variant="secondary"
                    size="lg"
                    disabled={finished}
                  >
                    <Play size={16} className="mr-1" /> Play Reference
                  </Button>
                  <Button
                    onClick={handleStep}
                    disabled={loading || finished}
                    size="lg"
                    variant={finished ? "secondary" : "default"}
                  >
                    {finished ? "Completed" : loading ? "Listening..." : "Check Swara"}
                  </Button>
                </div>
                <div className="flex items-center gap-2">
                  <Button variant="ghost" size="sm" onClick={handleEndSession}>
                    <X className="mr-1 h-4 w-4" /> End & Save
                  </Button>
                  <Button variant="ghost" size="sm" onClick={resetSession}>
                    <RefreshCw className="mr-1 h-4 w-4" /> Reset
                  </Button>
                </div>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {sessionActive && (
        <Card>
          <CardContent className="space-y-3 text-center">
            <div className="flex flex-wrap items-center justify-center gap-3">
              <Badge variant={statusMap[feedback] || "neutral"}>{feedback}</Badge>
              <span className="text-sm text-secondary">
                Step {Math.min(progress.current + 1, progress.total)} of {progress.total}
              </span>
            </div>
            {guidance && (
              <p className="mx-auto max-w-xl rounded-2xl bg-hover border border-subtle px-5 py-3 text-sm text-secondary leading-relaxed">
                {guidance}
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {sessionActive && (
        <div className="grid gap-4 lg:grid-cols-4">
          <Card>
            <CardContent className="space-y-2">
              <p className="text-sm text-secondary">Current Target</p>
              <p className="text-3xl font-semibold text-primary">{targetLabel}</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="space-y-2">
              <p className="text-sm text-secondary">Detected Swara</p>
              <p className="text-3xl font-semibold text-primary">{detected}</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="space-y-2">
              <p className="text-sm text-secondary">Feedback</p>
              <p className="text-lg font-semibold text-primary">{feedback}</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="space-y-2">
              <p className="text-sm text-secondary">Stability Score</p>
              <p className="text-3xl font-semibold text-primary">
                {stability !== null ? stability.toFixed(2) : "--"}
              </p>
            </CardContent>
          </Card>
        </div>
      )}
    </motion.div>
  );
};

export default RagaMode;
