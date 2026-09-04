import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Music } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { fetchRagas, ragaPractice } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import useCalibration from "../hooks/useCalibration.js";

const RagaMode = () => {
  const [ragas, setRagas] = useState({});
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState("Select a raga to begin.");
  const [detected, setDetected] = useState("--");
  const [stability, setStability] = useState(null);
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

  const ragaInfo = useMemo(() => ragas[selected] || {}, [ragas, selected]);

  const handlePractice = async () => {
    if (!selected) {
      notify("Pick a raga first");
      return;
    }
    setLoading(true);
    try {
      const data = await ragaPractice({
        raga: selected,
        exercise: ragaInfo.swaras,
        sa: calibration.saFreq ?? undefined,
      });
      setFeedback(data.feedback || "Try again");
      setDetected(data.detected || "--");
      setStability(data.stability_score ?? null);
    } catch (error) {
      setFeedback("Backend offline");
    } finally {
      setLoading(false);
    }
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
          <h2 className="font-display text-3xl font-semibold">Raga Mode</h2>
          <p className="text-secondary">
            Practice within the swara constraints of each raga and get instant
            raga-aware feedback.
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
              onChange={(event) => setSelected(event.target.value)}
              className="w-full rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary"
            >
              {Object.keys(ragas).map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            <div className="flex flex-wrap gap-2">
              {(ragaInfo.swaras || []).map((swara) => (
                <Badge key={`${selected}-${swara}`} variant="neutral">
                  {swara}
                </Badge>
              ))}
            </div>
          </div>
          <div className="flex flex-col justify-between gap-3 rounded-2xl border border-subtle bg-card p-4">
            <div className="space-y-2 text-sm">
              <p className="text-secondary">Raga type</p>
              <p className="text-lg font-semibold text-primary">{ragaInfo.type || "--"}</p>
              <p className="text-muted">Arohanam: {ragaInfo.arohana || "--"}</p>
              <p className="text-muted">Avarohanam: {ragaInfo.avarohana || "--"}</p>
            </div>
            <Button onClick={handlePractice} disabled={loading}>
              {loading ? "Listening..." : "Practice Note"}
            </Button>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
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
    </motion.div>
  );
};

export default RagaMode;
