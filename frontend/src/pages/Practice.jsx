import { useEffect, useState } from "react";
import Modal from "../components/Modal.jsx";
import { motion } from "framer-motion";
import { Mic, Music, Play, RefreshCw, X } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { practiceStep, saveSession, startSession } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import useReferenceTone from "../hooks/useReferenceTone.js";
import useCalibration from "../hooks/useCalibration.js";
import AnimatedWave from "../components/AnimatedWave.jsx";
import useAudioRecorder from "../hooks/useAudioRecorder.js";

const statusMap = {
  Correct: "success",
  "Too Sharp": "warning",
  "Too Flat": "danger",
  "No sound detected": "danger",
};

const Practice = () => {
  const recorder = useAudioRecorder();
  const [listening, setListening] = useState(false);
  const [feedback, setFeedback] = useState("Awaiting input");
  const [guidance, setGuidance] = useState("");
  const [target, setTarget] = useState("Sa");
  const [progress, setProgress] = useState({ current: 0, total: 8 });
  const [sessionActive, setSessionActive] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [lesson, setLesson] = useState(["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni", "Sa'"]);
  const [selectedLesson, setSelectedLesson] = useState("lesson1");
  const [confidence, setConfidence] = useState(null);
  const [stability, setStability] = useState(null);
  const [retries, setRetries] = useState(0);
  const [threshold, setThreshold] = useState(0.62);
  const [longNote, setLongNote] = useState(false);
  const [calibOpen, setCalibOpen] = useState(false);
  const [calibResult, setCalibResult] = useState(null);
  const [calibListening, setCalibListening] = useState(false);
  const [manualSa, setManualSa] = useState("");
  const [manualError, setManualError] = useState("");
  const calibration = useCalibration();
  const { notify } = useToast();

  useEffect(() => {
    if (calibration.error) {
      notify(calibration.error);
    }
  }, [calibration.error, notify]);

  const { playTone: playTargetTone, stopTone } = useReferenceTone(calibration.saFreq);

  const handleStartSession = async () => {
    try {
      const data = await startSession(selectedLesson);
      if (data?.session_id) {
        setSessionId(data.session_id);
      }
      setLesson(data.swaras || lesson);
      setTarget(data.swaras ? data.swaras[0] : "Sa");
      setProgress({ current: 0, total: data.swaras?.length || 8 });
      setConfidence(null);
      setStability(null);
      setRetries(0);
      setGuidance("");
      setFeedback("Awaiting input");
      setSessionActive(true);
      notify("Session started");
      playTargetTone(data.swaras?.[0]);
    } catch (error) {
      notify("Couldn't start practice. Check your connection and try again.");
    }
  };

  const handleStep = async () => {
    setListening(true);
    setGuidance("");
    try {
      const targetDuration = longNote ? 3.0 : 2.0;
      stopTone();
      setFeedback("Listening to your violin...");
      const { blob: audioBlob } = await recorder.recordClip(targetDuration);

      setFeedback("Analyzing swara...");
      const data = await practiceStep({
        audioBlob,
        retries,
        duration: targetDuration,
        sa: calibration.saFreq ?? undefined,
        session_id: sessionId || undefined,
      });
      if (data?.session_id) {
        setSessionId(data.session_id);
      }
      setFeedback(data.feedback || "Awaiting input");
      setTarget(data.target || target);
      setGuidance(data.guidance || "");
      setConfidence(typeof data.confidence === "number" ? data.confidence : null);
      setStability(typeof data.stability_score === "number" ? data.stability_score : null);
      setThreshold(data.threshold ?? threshold);

      // Use server's authoritative `next_index` / `next_target` instead of
      // computing locally — backend's `accepted` gate decides whether to
      // advance, and the client just reflects the state.
      const accepted = data.accepted ?? data.correct;
      const total = data.total || lesson.length;
      const finished = !!data.finished;

      if (accepted && !finished) {
        const nextIndex = typeof data.next_index === "number" ? data.next_index : data.current_index + 1;
        const nextTarget = data.next_target || (lesson[nextIndex] ?? null);
        if (nextTarget) {
          setTarget(nextTarget);
          playTargetTone(nextTarget);
        }
        setProgress({ current: nextIndex, total });
        setRetries(0);
      } else if (finished) {
        setProgress({ current: total, total });
        setFeedback("Lesson complete");
        setRetries(0);
      } else {
        setRetries((prev) => prev + 1);
        if (typeof data.next_index === "number") {
          setProgress({ current: data.next_index, total });
        }
      }
    } catch (error) {
      const msg = error?.response?.data?.error || error?.message;
      if (msg?.includes("No active session")) {
        setFeedback("Session expired");
        setGuidance("Start a new session by clicking 'Start Session'.");
      } else if (msg?.includes("Microphone") || msg?.includes("permission") || msg?.includes("Audio capture")) {
        setFeedback("Mic error");
        setGuidance(msg.startsWith("Microphone") ? msg : "Allow microphone access and try again.");
      } else {
        const isOffline = typeof navigator !== "undefined" && (!navigator.onLine || msg?.includes("Network Error") || error?.code === "ERR_NETWORK");
        setFeedback(isOffline ? "Reconnecting..." : "Retry Swara");
        setGuidance(
          isOffline
            ? "Network connection interrupted. Check your internet connection and try again."
            : "Temporary lag or audio issue. Tap 'Play Next Swara' to try again."
        );
      }
    } finally {
      setListening(false);
    }
  };

  const handleEndSession = async () => {
    try {
      await saveSession(sessionId ? { session_id: sessionId } : {});
      setSessionActive(false);
      setSessionId(null);
      notify("Session saved");
    } catch (error) {
      notify("Failed to save session");
    }
  };

  const openCalibration = () => {
    if (!calibListening) setCalibResult(null);
    setManualError("");
    setCalibOpen(true);
  };

  const runCalibration = async () => {
    stopTone();
    setCalibListening(true);
    try {
      const result = await calibration.calibrate(3.0);
      setCalibResult(result);
    } catch (err) {
      setCalibResult({ fallback: true, reason: "error" });
    } finally {
      setCalibListening(false);
    }
  };

  const confirmCalibration = async () => {
    if (!calibResult || calibResult.fallback) return;
    await calibration.confirm(calibResult);
    setCalibOpen(false);
    notify(`Sa calibrated to ${calibResult.sa_freq.toFixed(1)} Hz (${calibResult.note_name || "n/a"})`);
  };

  const applyManualSa = () => {
    const value = parseFloat(manualSa);
    if (!Number.isFinite(value) || value < 60 || value > 1500) {
      setManualError("Enter a frequency from 60 to 1500 Hz.");
      return;
    }
    calibration.setManual(value);
    setCalibOpen(false);
    notify(`Sa set to ${value.toFixed(1)} Hz`);
  };

  const resetCalibration = () => {
    calibration.reset();
    setCalibOpen(false);
    notify("Reverted to default Sa (220 Hz)");
  };

  const closeCalibration = () => {
    if (calibListening && !calibration.isAnalyzing) return;
    setCalibOpen(false);
  };

  const errorTip = calibration.isCalibrated
    ? `Sa: ${calibration.saFreq.toFixed(1)} Hz${calibration.meta?.note_name ? ` (${calibration.meta.note_name})` : ""}`
    : "Sa: 220.0 Hz (default)";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-6"
    >
      <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h2 className="font-display text-3xl font-semibold text-primary">Real-time Practice</h2>
          <p className="text-secondary">
            Listen to the reference tone, then play the swara on your violin.
            The system evaluates your pitch accuracy.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={calibration.isCalibrated ? "success" : "neutral"}>
            {errorTip}
          </Badge>
          <Button variant="secondary" size="sm" onClick={openCalibration} disabled={listening}>
            <Music className="mr-1 h-4 w-4" /> {calibration.isAnalyzing ? "Analyzing Sa..." : "Calibrate Sa"}
          </Button>
          {calibration.isCalibrated && (
            <Button variant="ghost" size="sm" onClick={resetCalibration}>
              Reset
            </Button>
          )}
        </div>
      </section>

      <Card>
        <CardContent className="flex flex-col items-center gap-4 sm:gap-6 text-center">
          <p className="text-sm text-secondary">Play:</p>
          <h1 className="font-display text-6xl font-semibold text-primary">{target}</h1>
          <Badge variant={statusMap[feedback] || "neutral"}>{feedback}</Badge>
          {guidance && (
            <p className="max-w-lg rounded-2xl bg-hover border border-subtle px-5 py-3 text-sm text-secondary leading-relaxed">
              {guidance}
            </p>
          )}
          <div className={sessionActive ? "flex flex-wrap items-center justify-center gap-3 text-xs text-muted" : "hidden"}>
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
          <label className="flex min-h-11 cursor-pointer items-center gap-3 text-left text-sm text-secondary">
            <input
              type="checkbox"
              checked={longNote}
              onChange={(event) => setLongNote(event.target.checked)}
              className="h-4 w-4 rounded border-subtle bg-input"
            />
            Long-note mode (3s capture, better for sustained gamakas)
          </label>
          <div className="flex items-center gap-3 rounded-2xl border border-subtle bg-card px-4 py-3">
            <Mic className="text-accent" />
            {listening ? <AnimatedWave /> : <span className="text-secondary">Microphone idle</span>}
          </div>
          <div className="grid w-full gap-2 sm:flex sm:flex-wrap sm:justify-center sm:gap-3">
            {!sessionActive ? (
              <>
                <select
                  aria-label="Practice lesson"
                  value={selectedLesson}
                  onChange={(e) => setSelectedLesson(e.target.value)}
                  className="rounded-lg border border-subtle bg-input px-3 py-2 text-sm text-primary w-full min-w-0 sm:w-auto"
                >
                  <option value="lesson1">Lesson 1: Full Saptak (8 swaras)</option>
                  <option value="lesson2">Lesson 2: Full Saptak (8 swaras)</option>
                  <option value="lesson3">Lesson 3: 7 Swaras (no upper Sa)</option>
                </select>
                <Button size="lg" onClick={handleStartSession}>
                  Start Session
                </Button>
              </>
            ) : (
              <>
                <Button size="lg" disabled={listening} onClick={() => playTargetTone(target)} variant="secondary">
                  <Play size={16} className="mr-1" /> Play Reference
                </Button>
                <Button size="lg" onClick={handleStep} disabled={listening}>
                  {listening ? "Listening..." : "Check Swara"}
                </Button>
                <Button variant="secondary" size="lg" onClick={handleEndSession} disabled={listening}>
                  End Session
                </Button>
              </>
            )}
          </div>
        </CardContent>
      </Card>

      {calibOpen && (
        <Modal label="Calibrate Sa" onDismiss={closeCalibration}>
          <div className="rounded-3xl border border-subtle bg-modal p-4 sm:p-6">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="font-display text-2xl font-semibold text-primary">Calibrate Sa</h3>
                <p className="mt-1 text-sm text-secondary">
                  Set your tonic so the app can recognise swaras in your tuning.
                </p>
              </div>
              {(!calibListening || calibration.isAnalyzing) && (
                <button
                  onClick={() => setCalibOpen(false)}
                  className="flex shrink-0 items-center justify-center rounded-full p-1 text-muted hover:bg-hover"
                  aria-label="Close"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>

            <div className="mt-5 space-y-4">
              {/* Manual entry is the most reliable path — promoted to top */}
              <div className="rounded-2xl border border-subtle bg-hover p-4">
                <label htmlFor="manual-sa" className="text-sm font-semibold text-primary">
                  Enter your Sa frequency (Hz)
                </label>
                <div className="mt-2 flex gap-2">
                  <input
                    id="manual-sa"
                    type="number"
                    inputMode="decimal"
                    step="0.1"
                    min="60"
                    max="1500"
                    value={manualSa}
                    onChange={(event) => {
                      setManualSa(event.target.value);
                      setManualError("");
                    }}
                    placeholder="e.g. 220"
                    className="flex-1 rounded-lg border border-subtle bg-input px-3 py-2 text-sm text-primary"
                  />
                  <Button size="sm" onClick={applyManualSa}>
                    Apply
                  </Button>
                </div>
                {manualError && <p role="alert" className="mt-2 text-sm text-error">{manualError}</p>}
                <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {[
                    { label: "A3 · 220", value: 220 },
                    { label: "G3 · 196", value: 196 },
                    { label: "B3 · 247", value: 246.94 },
                    { label: "C4 · 262", value: 261.63 },
                  ].map((preset) => (
                    <button
                      key={preset.label}
                      type="button"
                      onClick={() => {
                        setManualSa(String(preset.value));
                        calibration.setManual(preset.value);
                        setCalibOpen(false);
                        notify(`Sa set to ${preset.label}`);
                      }}
                      className="rounded-lg border border-subtle bg-card px-2.5 py-1 text-xs text-secondary hover:border-hover"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
                <p className="mt-2 text-xs text-muted">
                  Tip: use a phone tuner app to find your violin's Sa.
                </p>
              </div>

              <div className="flex items-center gap-3 text-xs text-muted">
                <div className="h-px flex-1 bg-border" />
                <span>or record</span>
                <div className="h-px flex-1 bg-border" />
              </div>

              {/* Recording block — separate, single-purpose */}
              {!calibResult && !calibListening && (
                <div className="flex flex-col items-center gap-3 rounded-2xl border border-subtle bg-hover p-5 text-center">
                  <Mic className="h-7 w-7 text-accent" />
                  <p className="text-sm text-secondary">
                    Play a steady Sa for 3 seconds near your device’s microphone.
                  </p>
                  <Button onClick={runCalibration} size="sm" variant="secondary">
                    <Mic size={16} className="mr-1" /> Record
                  </Button>
                </div>
              )}

              {!calibResult && calibListening && (
                <div className="flex flex-col items-center gap-3 rounded-2xl border border-subtle bg-hover p-5 text-center">
                  {!calibration.isAnalyzing && <Mic className="h-7 w-7 text-accent" />}
                  <AnimatedWave />
                  <p role="status" className="text-sm text-secondary">
                    {calibration.isAnalyzing ? "Recording finished. Analyzing your Sa..." : "Listening. Play a steady Sa..."}
                  </p>
                </div>
              )}

              {calibResult && calibResult.fallback && (
                <div
                  className="rounded-2xl border p-3 text-sm"
                  style={{
                    borderColor: "var(--error)",
                    backgroundColor: "color-mix(in srgb, var(--error) 10%, transparent)",
                  }}
                >
                  <p className="font-semibold text-error">Couldn't detect a Sa</p>
                  <p className="mt-1 text-xs text-secondary">
                    {calibResult.reason === "silent"
                      ? `Mic level too low (rms ${calibResult.rms ?? "?"}). Use the manual entry above — that's the most reliable.`
                      : calibResult.reason === "no_pitch"
                      ? "Mic heard sound but no clear pitch. Try a louder, steadier note, or use manual entry above."
                      : calibration.error || "Could not record. Use the manual entry above."}
                  </p>
                  <div className="mt-2 flex justify-end">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setCalibResult(null);
                        setCalibListening(false);
                      }}
                    >
                      <RefreshCw className="mr-1 h-3 w-3" /> Try again
                    </Button>
                  </div>
                </div>
              )}

              {calibResult && !calibResult.fallback && (
                <div className="space-y-2 rounded-2xl border border-subtle bg-hover p-4">
                  <div className="flex items-baseline justify-between">
                    <span className="text-sm text-secondary">Detected</span>
                    <span className="text-xl font-semibold text-primary">
                      {calibResult.sa_freq.toFixed(1)} Hz
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between text-sm">
                    <span className="text-muted">Note</span>
                    <span className="text-primary">{calibResult.note_name || "--"}</span>
                  </div>
                  <div className="flex items-baseline justify-between text-sm">
                    <span className="text-muted">Stability</span>
                    <span className="text-primary">
                      {calibResult.stability !== undefined
                        ? `${Math.round(calibResult.stability * 100)}%`
                        : "--"}
                    </span>
                  </div>
                  {calibResult.low_stability && (
                    <p
                      className="rounded-lg px-3 py-2 text-xs"
                      style={{
                        color: "var(--warning)",
                        backgroundColor:
                          "color-mix(in srgb, var(--warning) 15%, transparent)",
                      }}
                    >
                      Note wavers a bit. Manual entry above may be more reliable.
                    </p>
                  )}
                  <div className="flex flex-wrap justify-end gap-2 pt-1">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setCalibResult(null);
                        setCalibListening(false);
                      }}
                    >
                      Re-record
                    </Button>
                    <Button size="sm" onClick={confirmCalibration}>
                      Use this Sa
                    </Button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </Modal>
      )}
    </motion.div>
  );
};

export default Practice;