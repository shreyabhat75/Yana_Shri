import { useEffect, useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Music,
  RefreshCw,
  Play,
  Mic,
  X,
  Info,
  Layers,
  Sparkles,
  ArrowUpRight,
  ArrowDownRight,
  CheckCircle2,
  XCircle,
} from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import {
  fetchRagas,
  ragaPractice,
  practiceSequence,
  saveSession,
} from "../services/api";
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

// Comprehensive Carnatic Swara Lakshana metadata dictionary
const SWARA_LAKSHANA_DICT = {
  Sa: {
    name: "Shadjam",
    symbol: "S",
    ratioStr: "1 / 1",
    ratio: 1.0,
    cents: 0,
    description: "The fundamental tonic. Natural, unalterable (Achala swara). Sound of the peacock.",
    gamaka: "Steadily held (Nishkampa) or subtle shake.",
    violinNote: "Played on open G string (or open string of tonic pitch).",
  },
  Ri1: {
    name: "Shuddha Rishabham",
    symbol: "R₁",
    ratioStr: "16 / 15",
    ratio: 16 / 15,
    cents: 111.7,
    description: "First flat second degree. Tender, devotional, characteristic of Mayamalavagowla & Malahari.",
    gamaka: "Kampita oscillation oscillating towards Sa.",
    violinNote: "First finger placed very close to the nut on G string.",
  },
  Ri2: {
    name: "Chatusruti Rishabham",
    symbol: "R₂",
    ratioStr: "9 / 8",
    ratio: 9 / 8,
    cents: 203.9,
    description: "Major second degree. Bright, heroic, standard in Mohanam & Shankarabharanam.",
    gamaka: "Steady note or Nokku from Ga.",
    violinNote: "First finger in standard full-step position on G string.",
  },
  Ga2: {
    name: "Sadharana Gandharam",
    symbol: "G₂",
    ratioStr: "6 / 5",
    ratio: 6 / 5,
    cents: 315.6,
    description: "Minor third. Melancholic, pensive, expressive of Karuna rasa (Kharaharapriya).",
    gamaka: "Intense Kampita oscillation between Ri2 and Ga2.",
    violinNote: "Second finger close to first finger.",
  },
  Ga3: {
    name: "Antara Gandharam",
    symbol: "G₃",
    ratioStr: "5 / 4",
    ratio: 5 / 4,
    cents: 386.3,
    description: "Major third. Luminous, peaceful, standard in Mohanam, Kalyani, Mayamalavagowla.",
    gamaka: "Steady or gentle Kampita oscillation towards Ma.",
    violinNote: "Second finger placed high (major third position).",
  },
  Ma1: {
    name: "Shuddha Madhyamam",
    symbol: "M₁",
    ratioStr: "4 / 3",
    ratio: 4 / 3,
    cents: 498.0,
    description: "Natural fourth degree. Soft, soothing, grounding semi-tonic.",
    gamaka: "Steady or subtle Kampita vibration.",
    violinNote: "Third finger placed next to second finger.",
  },
  Ma2: {
    name: "Prati Madhyamam",
    symbol: "M₂",
    ratioStr: "45 / 32",
    ratio: 45 / 32,
    cents: 590.2,
    description: "Sharp/augmented fourth degree. Majestic, brilliant, characteristic of Kalyani.",
    gamaka: "Tense oscillation leaning towards Pa.",
    violinNote: "Third finger placed high towards Pa position.",
  },
  Pa: {
    name: "Panchamam",
    symbol: "P",
    ratioStr: "3 / 2",
    ratio: 1.5,
    cents: 702.0,
    description: "Perfect fifth. Invariant tonic pillar (Achala swara). Sound of the cuckoo.",
    gamaka: "Steadily held (Nishkampa). Pristine tuning required.",
    violinNote: "Open D string (in traditional Pa-Sa tuning).",
  },
  Dha1: {
    name: "Shuddha Dhaivatam",
    symbol: "D₁",
    ratioStr: "8 / 5",
    ratio: 8 / 5,
    cents: 813.7,
    description: "Minor sixth degree. Plaintive, deeply emotive, standard in Mayamalavagowla & Malahari.",
    gamaka: "Kampita oscillation rising from Pa.",
    violinNote: "First finger close to the nut on D string.",
  },
  Dha2: {
    name: "Chatusruti Dhaivatam",
    symbol: "D₂",
    ratioStr: "5 / 3",
    ratio: 5 / 3,
    cents: 884.4,
    description: "Major sixth degree. Joyous, resolute, standard in Mohanam & Shankarabharanam.",
    gamaka: "Steady note or subtle slide (Jaru) from Ni.",
    violinNote: "First finger in standard full-step position on D string.",
  },
  Ni2: {
    name: "Kaishiki Nishadham",
    symbol: "N₂",
    ratioStr: "9 / 5",
    ratio: 9 / 5,
    cents: 1017.6,
    description: "Minor seventh degree. Yearning, passionate, standard in Kharaharapriya & Todi.",
    gamaka: "Strong oscillation between Dha2 and Ni2.",
    violinNote: "Second finger close to first finger.",
  },
  Ni3: {
    name: "Kakali Nishadham",
    symbol: "N₃",
    ratioStr: "15 / 8",
    ratio: 15 / 8,
    cents: 1088.3,
    description: "Major seventh degree. Leading tone right beneath upper Sa. Bright and expectant.",
    gamaka: "Steady or upward touch towards Tara Sthayi Sa.",
    violinNote: "Second finger placed high (major seventh).",
  },
  "Sa'": {
    name: "Tara Sthayi Shadjam",
    symbol: "Ṡ",
    ratioStr: "2 / 1",
    ratio: 2.0,
    cents: 1200.0,
    description: "Upper octave tonic. Peak resolution of the ascending Arohana.",
    gamaka: "Clear, triumphant sustained tone.",
    violinNote: "Third or fourth finger high on D string, or open A/E string.",
  },
};

const getLakshana = (swara) => {
  if (!swara) return null;
  const clean = swara.trim();
  if (SWARA_LAKSHANA_DICT[clean]) return SWARA_LAKSHANA_DICT[clean];
  // Strip digits if not found directly
  const base = clean.replace(/[0-9']/g, "");
  return SWARA_LAKSHANA_DICT[base] || SWARA_LAKSHANA_DICT["Sa"];
};

const RagaMode = () => {
  const recorder = useAudioRecorder();
  const [ragas, setRagas] = useState({});
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState("guided"); // 'guided' | 'sequence'
  const [scaleDirection, setScaleDirection] = useState("arohana"); // 'arohana' | 'avarohana' | 'both'
  const [selectedLakshanaSwara, setSelectedLakshanaSwara] = useState(null);

  // Guided Practice Session state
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

  // Sequence Practice Mode state
  const [customSequenceInput, setCustomSequenceInput] = useState("");
  const [sequenceLoading, setSequenceLoading] = useState(false);
  const [sequenceResult, setSequenceResult] = useState(null);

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
        notify("Couldn’t load ragas. Please try again.");
      }
    };
    load();
  }, [notify]);

  const ragaInfo = useMemo(() => ragas[selected] || {}, [ragas, selected]);

  // Build the active exercise based on chosen scale direction
  const exercise = useMemo(() => {
    let arohana = (ragaInfo.arohana || "").split(/\s+/).filter(Boolean);
    let avarohana = (ragaInfo.avarohana || "").split(/\s+/).filter(Boolean);
    const baseSwaras = ragaInfo.swaras || [];

    // Ensure terminal note of arohana is Sa' (Tara Sthayi Shadjam)
    if (arohana.length > 0) {
      if (arohana[arohana.length - 1] === "Sa") {
        arohana[arohana.length - 1] = "Sa'";
      }
    } else if (baseSwaras.length > 0) {
      arohana = [...baseSwaras, "Sa'"];
    }

    // Ensure initial note of avarohana is Sa' and terminal note is Sa
    if (avarohana.length > 0) {
      if (avarohana[0] === "Sa") {
        avarohana[0] = "Sa'";
      }
    } else if (baseSwaras.length > 0) {
      avarohana = ["Sa'", ...[...baseSwaras].reverse()];
    }

    if (scaleDirection === "arohana") {
      return arohana;
    }
    if (scaleDirection === "avarohana") {
      return avarohana;
    }
    // Both: ascending scale followed by descending scale (omitting duplicated upper Sa')
    return [...arohana, ...avarohana.slice(1)];
  }, [ragaInfo, scaleDirection]);

  const variants = useMemo(() => ragaInfo.variants || [], [ragaInfo]);

  const labelFor = (swara) => {
    if (!swara) return "--";
    if (swara === "Sa'") return "Sa'";
    const clean = swara.replace("'", "");
    const baseSwaras = ragaInfo.swaras || [];
    const index = baseSwaras.indexOf(clean);
    if (index >= 0 && variants[index]) {
      return swara.endsWith("'") ? `${variants[index]}'` : variants[index];
    }
    return swara;
  };

  const { playTone, stopTone } = useReferenceTone(calibration.saFreq);
  const playReference = (swara) => playTone(labelFor(swara));

  const resetSession = () => {
    stopTone();
    setSelectedLakshanaSwara(null);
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
    notify(`Session started — ${selected} (${scaleDirection})`);
    playReference(exercise[0]);
  };

  const handleStep = async () => {
    if (!sessionActive || !selected) return;
    setLoading(true);
    setGuidance("");
    try {
      stopTone();
      setFeedback("Listening to your violin...");
      const { blob: audioBlob } = await recorder.recordClip(2.0);

      setFeedback("Analyzing swara...");
      const data = await ragaPractice({
        audioBlob,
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
        setGuidance("You completed every swara of this scale. Reset to practice again.");
        setRetries(0);
        setFinished(true);
      } else {
        setRetries((prev) => prev + 1);
        if (typeof data.current_index === "number") {
          setProgress({ current: data.current_index, total });
        }
      }
    } catch (error) {
      const msg = error?.response?.data?.error || error?.message;
      if (error?.response?.status === 400 && msg && !msg.includes("microphone") && !msg.includes("audio")) {
        setSessionId(null);
        setGuidance(msg);
        setFeedback("Session reset — press Check Swara to continue.");
      } else {
        setFeedback("Input error");
        setGuidance(msg?.startsWith("Microphone") ? msg : "Please ensure your microphone is active.");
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

  // Sequence Practice Handler
  const handleSequencePractice = async () => {
    const rawSeq = customSequenceInput.trim() || exercise.slice(0, 4).join(" ");
    const seqArray = rawSeq.split(/\s+/).filter(Boolean);
    if (!seqArray.length) {
      notify("Please enter or pick a swara sequence.");
      return;
    }

    setSequenceLoading(true);
    setSequenceResult(null);
    try {
      stopTone();
      notify("Listening: play your phrase steadily...");
      const { blob: audioBlob } = await recorder.recordClip(4.0);
      const data = await practiceSequence({
        audioBlob,
        expected_swaras: seqArray,
        sa: calibration.saFreq ?? undefined,
        duration: 4.0,
      });
      setSequenceResult(data);
      notify(`Sequence evaluated: ${data.accuracy}% accuracy`);
    } catch (err) {
      notify(err.message?.startsWith("Microphone") ? err.message :
        err.code === "ECONNABORTED" ? "Analysis took too long. Please record again." :
        "Could not analyze this phrase. Check your connection and try again.");
    } finally {
      setSequenceLoading(false);
    }
  };

  useEffect(() => {
    if (selectedLakshanaSwara && window.matchMedia("(max-width: 1023px)").matches) {
      document.getElementById("swara-details")?.scrollIntoView({ block: "nearest" });
    }
  }, [selectedLakshanaSwara]);

  const targetLabel = target === "--" ? "--" : labelFor(target);
  const arohanaShown = useMemo(() => {
    const raw = ragaInfo.arohana_labeled || ragaInfo.arohana;
    if (!raw) return "--";
    const parts = raw.split(/\s+/).filter(Boolean);
    if (parts.length > 0 && parts[parts.length - 1] === "Sa") {
      parts[parts.length - 1] = "Sa'";
    }
    return parts.join(" ");
  }, [ragaInfo]);

  const avarohanaShown = useMemo(() => {
    const raw = ragaInfo.avarohana_labeled || ragaInfo.avarohana;
    if (!raw) return "--";
    const parts = raw.split(/\s+/).filter(Boolean);
    if (parts.length > 0 && parts[0] === "Sa") {
      parts[0] = "Sa'";
    }
    return parts.join(" ");
  }, [ragaInfo]);

  const lakshana = selectedLakshanaSwara ? getLakshana(selectedLakshanaSwara) : null;
  const currentSa = calibration.saFreq || 220.0;
  const lakshanaFreq = lakshana ? (currentSa * lakshana.ratio).toFixed(1) : null;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-6"
    >
      <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h2 className="font-display text-3xl font-semibold text-primary">Raga Mode</h2>
          <p className="text-secondary">
            Master Carnatic ragas: study swara lakshana, practice Arohana & Avarohana, and play phrase sequences together.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={calibration.isCalibrated ? "success" : "neutral"}>
            {calibration.isCalibrated
              ? `Sa: ${calibration.saFreq.toFixed(1)} Hz`
              : "Sa: 220.0 Hz (default)"}
          </Badge>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => notify("Calibrate Sa in Practice mode to personalize tonic.")}
          >
            <Music className="mr-1 h-4 w-4" /> Tonic Info
          </Button>
        </div>
      </section>

      {/* Mode Tabs */}
      <div className="grid grid-cols-2 gap-2 sm:flex border-b border-subtle pb-2">
        <button
          onClick={() => setActiveTab("guided")}
          className={`flex items-center justify-center gap-2 rounded-xl px-2 sm:px-4 py-2 text-sm font-semibold transition ${
            activeTab === "guided"
              ? "bg-accent text-white"
              : "text-secondary hover:bg-hover"
          }`}
        >
          <Sparkles size={16} /> <span>Guided Scale<span className="hidden sm:inline"> Practice</span></span>
        </button>
        <button
          onClick={() => setActiveTab("sequence")}
          className={`flex items-center justify-center gap-2 rounded-xl px-2 sm:px-4 py-2 text-sm font-semibold transition ${
            activeTab === "sequence"
              ? "bg-accent text-white"
              : "text-secondary hover:bg-hover"
          }`}
        >
          <Layers size={16} /> <span><span className="hidden sm:inline">Phrase &amp; </span>Sequence<span className="hidden sm:inline"> Mode</span></span>
        </button>
      </div>

      {/* Raga Selection Card */}
      <Card>
        <CardContent className="grid gap-4 sm:gap-6 xl:grid-cols-[1.2fr_1fr]">
          <div className="space-y-4">
            <div>
              <label className="text-xs font-semibold uppercase tracking-wider text-secondary">
                Select Raga
              </label>
              {/* High contrast select and options for dark mode visibility */}
              <select
                aria-label="Raga"
                value={selected}
                onChange={(event) => {
                  setSelected(event.target.value);
                  resetSession();
                }}
                className="mt-1 w-full rounded-2xl border border-subtle bg-slate-900 text-white font-medium px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-accent shadow-input"
              >
                {Object.keys(ragas).map((name) => (
                  <option key={name} value={name} className="bg-slate-900 text-white py-2">
                    {name} ({ragas[name]?.type || "Raga"})
                  </option>
                ))}
              </select>
            </div>

            {/* Scale Direction Toggle */}
            <div>
              <label className="text-xs font-semibold uppercase tracking-wider text-secondary">
                Scale Direction
              </label>
              <div className="mt-1 grid grid-cols-3 gap-1 sm:flex sm:flex-wrap sm:gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setScaleDirection("arohana");
                    resetSession();
                  }}
                  className={`flex flex-col sm:flex-row items-center justify-center gap-1 rounded-xl px-1 sm:px-3 py-1.5 text-xs font-semibold transition ${
                    scaleDirection === "arohana"
                      ? "bg-accent text-white"
                      : "border border-subtle bg-card text-secondary hover:bg-hover"
                  }`}
                >
                  <ArrowUpRight size={14} /> Arohana<span className="hidden sm:inline">(Ascending)</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setScaleDirection("avarohana");
                    resetSession();
                  }}
                  className={`flex flex-col sm:flex-row items-center justify-center gap-1 rounded-xl px-1 sm:px-3 py-1.5 text-xs font-semibold transition ${
                    scaleDirection === "avarohana"
                      ? "bg-accent text-white"
                      : "border border-subtle bg-card text-secondary hover:bg-hover"
                  }`}
                >
                  <ArrowDownRight size={14} /> Avarohana<span className="hidden sm:inline">(Descending)</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setScaleDirection("both");
                    resetSession();
                  }}
                  className={`flex flex-col sm:flex-row items-center justify-center gap-1 rounded-xl px-1 sm:px-3 py-1.5 text-xs font-semibold transition ${
                    scaleDirection === "both"
                      ? "bg-accent text-white"
                      : "border border-subtle bg-card text-secondary hover:bg-hover"
                  }`}
                >
                  <RefreshCw size={12} /> Full Scale<span className="hidden sm:inline">(Both)</span>
                </button>
              </div>
            </div>

            {/* Clickable Swaras for Lakshana */}
            <div>
              <div className="flex flex-wrap items-center justify-between gap-1 mb-1.5">
                <span className="text-xs font-semibold uppercase tracking-wider text-secondary">
                  Swarasthanas
                </span>
                <span className="text-[11px] text-muted flex items-center gap-1">
                  <Info size={12} /> Select a note for details
                </span>
              </div>
              <div className="flex flex-wrap gap-2">
                {exercise.map((swara, index) => {
                  const lbl = labelFor(swara);
                  const isTarget = sessionActive && !finished && progress.current === index;
                  return (
                    <button
                      key={`${selected}-${swara}-${index}`}
                      aria-current={isTarget ? "step" : undefined}
                      type="button"
                      onClick={() => setSelectedLakshanaSwara(lbl)}
                      className={`cursor-pointer rounded-xl px-3 py-1.5 text-xs font-semibold transition flex items-center gap-1.5 ${
                        isTarget
                          ? "bg-accent text-white ring-2 ring-accent"
                          : "border border-subtle bg-card text-primary hover:border-accent hover:bg-accent-light hover:text-accent"
                      }`}
                    >
                      <span>{lbl}</span>
                      <Info size={11} className="opacity-60" />
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-1 text-xs text-secondary rounded-xl bg-card border border-subtle p-3">
              <p><strong className="text-primary">Type:</strong> {ragaInfo.type || "--"}</p>
              <p><strong className="text-primary">Arohanam:</strong> {arohanaShown}</p>
              <p><strong className="text-primary">Avarohanam:</strong> {avarohanaShown}</p>
            </div>
          </div>

          {/* Right Column: Active Session Control */}
          {activeTab === "guided" ? (
            <div className="flex flex-col justify-between gap-3 rounded-2xl border border-subtle bg-hover/40 p-4">
              {!sessionActive ? (
                <div className="space-y-3">
                  <h4 className="font-semibold text-primary">Guided Scale Practice</h4>
                  <p className="text-xs text-secondary leading-relaxed">
                    Practice each note in order ({scaleDirection.toUpperCase()}). The app plays the reference tone, listens to your violin, and validates intonation.
                  </p>
                  <Button onClick={handleStartSession} disabled={loading} size="lg" className="w-full">
                    Start {scaleDirection === "arohana" ? "Arohana" : scaleDirection === "avarohana" ? "Avarohana" : "Scale"} Practice
                  </Button>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-secondary">Target Note</span>
                    <span className="text-2xl font-bold text-accent">{targetLabel}</span>
                  </div>
                  <div className="flex items-center justify-between text-xs text-secondary">
                    <span>Progress</span>
                    <span className="font-semibold text-primary">
                      {progress.current} / {progress.total}
                    </span>
                  </div>
                  <div className="h-2 bg-card rounded-full overflow-hidden border border-subtle">
                    <div
                      className="h-full bg-accent transition-all"
                      style={{
                        width: progress.total > 0 ? `${(progress.current / progress.total) * 100}%` : "0%",
                      }}
                    />
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-muted">
                    <span>Retries: {retries}</span>
                    <span>Confidence: {confidence !== null ? `${Math.round(confidence * 100)}%` : "--"}</span>
                    <span>Stability: {stability !== null ? `${Math.round(stability * 100)}%` : "--"}</span>
                  </div>
                  {loading && (
                    <div className="flex items-center gap-3 rounded-xl border border-subtle bg-card px-3 py-2 text-xs">
                      <Mic className="h-4 w-4 text-accent" />
                      <AnimatedWave />
                      <span className="text-secondary">Listening for {targetLabel}...</span>
                    </div>
                  )}
                  <div className="grid gap-2 min-[390px]:grid-cols-2">
                    <Button
                      onClick={() => playReference(target)}
                      variant="secondary"
                      size="sm"
                      className="flex-1"
                      disabled={finished || loading}
                    >
                      <Play size={14} className="mr-1" /> Reference
                    </Button>
                    <Button
                      onClick={handleStep}
                      disabled={loading || finished}
                      size="sm"
                      className="flex-1"
                      variant={finished ? "secondary" : "primary"}
                    >
                      {finished ? "Completed" : loading ? "Listening..." : "Check Swara"}
                    </Button>
                  </div>
                  <div className="flex flex-wrap justify-between gap-1 pt-1 border-t border-subtle">
                    <Button variant="ghost" size="sm" onClick={handleEndSession}>
                      <X className="mr-1 h-3.5 w-3.5" /> End & Save
                    </Button>
                    <Button variant="ghost" size="sm" onClick={resetSession}>
                      <RefreshCw className="mr-1 h-3.5 w-3.5" /> Reset
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            /* Sequence Mode Right Column */
            <div className="flex flex-col justify-between gap-3 rounded-2xl border border-subtle bg-hover/40 p-4">
              <div className="space-y-3">
                <h4 className="font-semibold text-primary">Play Sequence Together</h4>
                <p className="text-xs text-secondary leading-relaxed">
                  Play each note in order with a short pause between notes. Recording lasts four seconds.
                </p>
                <div>
                  <label htmlFor="target-phrase" className="text-xs text-muted">Target Phrase</label>
                  <input
                    id="target-phrase"
                    value={customSequenceInput}
                    onChange={(e) => setCustomSequenceInput(e.target.value)}
                    placeholder={exercise.slice(0, 4).join(" ") || "Sa Ri Ga Ma"}
                    className="mt-1 w-full rounded-xl border border-subtle bg-input px-3 py-2 text-xs text-primary font-mono"
                  />
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <span className="text-[11px] text-muted">Suggested:</span>
                  {[
                    exercise.slice(0, 3).join(" "),
                    exercise.slice(0, 4).join(" "),
                    exercise.slice(1, 5).join(" "),
                  ]
                    .filter(Boolean)
                    .map((s, i) => (
                      <button
                        key={i}
                        type="button"
                        onClick={() => setCustomSequenceInput(s)}
                        className="rounded-lg bg-card border border-subtle px-2 py-0.5 text-[11px] text-secondary hover:text-accent hover:border-accent"
                      >
                        {s}
                      </button>
                    ))}
                </div>
                <Button
                  onClick={handleSequencePractice}
                  disabled={sequenceLoading}
                  className="w-full"
                >
                  <Mic className="mr-1.5 h-4 w-4" />
                  {sequenceLoading ? "Listening & Analyzing (4s)..." : "Record Sequence"}
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Swara Lakshana Modal / Floating Details */}
      <AnimatePresence>
        {selectedLakshanaSwara && lakshana && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            id="swara-details"
            className="rounded-3xl border border-accent/30 bg-card p-4 sm:p-5 shadow-xl relative"
          >
            <button
              onClick={() => setSelectedLakshanaSwara(null)}
              aria-label="Close swara details"
              className="absolute right-1 top-1 flex items-center justify-center text-muted hover:text-primary transition"
            >
              <X size={18} />
            </button>
            <div className="flex items-start gap-2 pr-6 sm:gap-3">
              <div className="flex h-10 w-10 shrink-0 sm:h-12 sm:w-12 items-center justify-center rounded-2xl bg-accent-light text-accent font-bold text-xl">
                {lakshana.symbol}
              </div>
              <div className="space-y-1">
                <h3 className="text-lg sm:text-xl font-bold text-primary flex flex-wrap items-center gap-2">
                  <span>{lakshana.name}</span>
                  <Badge variant="aurora">{selectedLakshanaSwara}</Badge>
                </h3>
                <p className="text-xs text-muted">
                  Just Intonation Ratio: <strong>{lakshana.ratioStr}</strong> ({lakshana.cents.toFixed(1)} cents)
                  {lakshanaFreq ? ` • Pitch at current Sa: ${lakshanaFreq} Hz` : ""}
                </p>
              </div>
            </div>

            <div className="mt-4 grid gap-3 sm:grid-cols-3 text-xs">
              <div className="rounded-xl border border-subtle bg-hover/40 p-3">
                <p className="font-semibold text-primary mb-1">Acoustic Nature</p>
                <p className="text-secondary leading-relaxed">{lakshana.description}</p>
              </div>
              <div className="rounded-xl border border-subtle bg-hover/40 p-3">
                <p className="font-semibold text-primary mb-1">Gamaka & Articulation</p>
                <p className="text-secondary leading-relaxed">{lakshana.gamaka}</p>
              </div>
              <div className="rounded-xl border border-subtle bg-hover/40 p-3">
                <p className="font-semibold text-primary mb-1">Carnatic Violin Technique</p>
                <p className="text-secondary leading-relaxed">{lakshana.violinNote}</p>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap justify-end gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => playReference(selectedLakshanaSwara)}
              >
                <Play size={13} className="mr-1" /> Hear Swara Tone
              </Button>
              <Button size="sm" onClick={() => setSelectedLakshanaSwara(null)}>
                Got it
              </Button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Sequence Evaluation Results */}
      {activeTab === "sequence" && sequenceResult && (
        <Card>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-subtle pb-3">
              <div>
                <h3 className="text-lg font-semibold text-primary">Sequence Evaluation Result</h3>
                <p role="status" className="text-xs text-secondary">{sequenceResult.feedback}</p>
              </div>
              <Badge variant={sequenceResult.accuracy >= 75 ? "success" : "warning"}>
                {sequenceResult.accuracy}% Accuracy
              </Badge>
            </div>

            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-secondary">
                Note-by-Note Breakdown
              </p>
              <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
                {(sequenceResult.matches || []).map((m, idx) => (
                  <div
                    key={idx}
                    className={`rounded-xl border p-3 text-xs flex items-center justify-between ${
                      m.matched
                        ? "border-success/30 bg-success/10 text-success"
                        : "border-warning/30 bg-warning/10 text-secondary"
                    }`}
                  >
                    <div>
                      <p className="font-semibold text-sm">
                        Expected: {m.expected}
                      </p>
                      <p className="text-xs opacity-80">
                        Detected: {m.detected || "None"}
                      </p>
                    </div>
                    {m.matched ? (
                      <CheckCircle2 size={18} className="text-success" />
                    ) : (
                      <XCircle size={18} className="text-warning" />
                    )}
                  </div>
                ))}
              </div>
            </div>

            <p className="text-xs text-muted">
              Notes detected: {sequenceResult.notes_detected_count} • Tested at Sa: {sequenceResult.sa} Hz
            </p>
          </CardContent>
        </Card>
      )}

      {/* Guided Feedback Cards */}
      {activeTab === "guided" && sessionActive && (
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

      {activeTab === "guided" && sessionActive && (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-4">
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
