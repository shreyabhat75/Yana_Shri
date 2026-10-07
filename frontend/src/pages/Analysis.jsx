import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { uploadPractice, uploadLesson, fetchRagas } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";

const Analysis = () => {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [lessonMeta, setLessonMeta] = useState(null);
  const [ragas, setRagas] = useState({});
  const [selectedRaga, setSelectedRaga] = useState("");
  const [saFreq, setSaFreq] = useState("");
  const { notify } = useToast();

  useEffect(() => {
    const load = async () => {
      try {
        const data = await fetchRagas();
        setRagas(data || {});
      } catch (error) {
        // ignore
      }
    };
    load();
  }, []);

  const handleUpload = async () => {
    if (!file) {
      notify("Please select a file to upload.");
      return;
    }

    setLoading(true);
    try {
      const data = await uploadPractice(file, {
        raga: selectedRaga || undefined,
        sa: saFreq ? parseFloat(saFreq) : undefined,
      });
      setResult(data);
      setLessonMeta(null);
      notify("Analysis complete.");
    } catch (error) {
      const msg =
        error?.response?.data?.error ||
        (error?.code === "ECONNABORTED"
          ? "Analysis timed out - try a shorter clip."
          : error?.message || "");
      notify(msg ? `Upload failed: ${msg}` : "Backend offline");
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateLesson = async () => {
    if (!file) {
      notify("Please select a file to upload.");
      return;
    }
    setLoading(true);
    try {
      const data = await uploadLesson(file, { lesson_name: "lesson_from_analysis" });
      setLessonMeta(data);
      notify("Lesson generated from upload.");
    } catch (error) {
      notify("Failed to generate lesson.");
    } finally {
      setLoading(false);
    }
  };

  const chartData = (result?.graph?.data || []).map((value, index) => ({
    index,
    value,
  }));

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-8"
    >
      <section>
        <h2 className="font-display text-3xl font-semibold">Session Analysis</h2>
        <p className="text-secondary">
          Upload a practice recording to see pitch contour, swara sequence, and
          accuracy metrics.
        </p>
      </section>

      <Card>
        <CardContent className="flex flex-col gap-4">
          <input
            type="file"
            accept="video/*,audio/*"
            onChange={(event) => setFile(event.target.files[0])}
            className="rounded-2xl border border-subtle bg-card p-3"
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <select
              value={selectedRaga}
              onChange={(event) => setSelectedRaga(event.target.value)}
              className="rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary"
            >
              <option value="">No Raga (General Analysis)</option>
              {Object.keys(ragas).map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            <input
              type="number"
              step="0.1"
              min="60"
              max="1500"
              placeholder="Sa Frequency (Hz) - optional"
              value={saFreq}
              onChange={(event) => setSaFreq(event.target.value)}
              className="rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary"
            />
          </div>
          <Button onClick={handleUpload} disabled={loading}>
            {loading ? "Processing..." : "Analyze"}
          </Button>
          <Button variant="secondary" onClick={handleGenerateLesson} disabled={loading}>
            {loading ? "Processing..." : "Generate Lesson"}
          </Button>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardContent>
            <h3 className="text-lg font-semibold">Pitch Contour</h3>
            <div className="mt-4 h-64">
              {loading ? (
                <div className="h-full w-full rounded-2xl border border-subtle bg-card" />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <XAxis dataKey="index" hide />
                    <YAxis stroke="#4ade80" />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="value"
                      stroke="#34d399"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-4">
            <h3 className="text-lg font-semibold">Swara Sequence</h3>
            {loading ? (
              <div className="h-6 w-full rounded-2xl border border-subtle bg-card" />
            ) : (
              <div className="flex flex-wrap gap-2">
                {(result?.summary || result?.notes || ["Sa", "Ri", "Ga", "Ma"]).map((swara, i) => (
                  <Badge key={`${swara}-${i}`} variant="neutral">
                    {swara}
                  </Badge>
                ))}
              </div>
            )}
            <div>
              <p className="text-sm text-secondary">Accuracy</p>
              <p className="text-3xl font-semibold">
                {typeof result?.accuracy === "number"
                  ? `${result.accuracy}%`
                  : "--"}
              </p>
            </div>
            {result?.feedback ? (
              <div className="rounded-2xl border border-subtle bg-card p-3 text-sm">
                <p className="font-semibold">Feedback</p>
                <p className="mt-1 text-secondary">{result.feedback}</p>
              </div>
            ) : null}
            {result?.sa_freq ? (
              <div className="text-sm text-secondary">
                Sa = {Math.round(result.sa_freq)} Hz
                {result.sa_source === "estimated"
                  ? " (auto-detected from your recording)"
                  : result.sa_source === "default"
                  ? " (default - enter your Sa above for accurate labels)"
                  : ""}
              </div>
            ) : null}
            {result?.expected_swaras && (
              <div className="text-sm text-secondary">
                <p>Expected: {result.expected_swaras.join(" → ")}</p>
              </div>
            )}
            {result?.out_of_bounds && result.out_of_bounds.length > 0 && (
              <div className="rounded-2xl border border-error/50 bg-error/10 p-3 text-sm text-error">
                <p className="font-semibold">Out-of-raga notes detected:</p>
                <p>{result.out_of_bounds.map(([swara, count]) => `${swara} (${count})`).join(", ")}</p>
              </div>
            )}
            {lessonMeta ? (
              <div className="rounded-2xl border border-subtle bg-card p-3 text-sm text-secondary">
                Lesson saved as <span className="font-semibold">{lessonMeta.lesson_name}</span>.
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </motion.div>
  );
};

export default Analysis;
