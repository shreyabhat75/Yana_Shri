import { useState, useEffect, useRef } from "react";
import { motion } from "framer-motion";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { uploadPractice, uploadLesson, fetchRagas } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import { Music, Sparkles, Info, CheckCircle2, AlertCircle } from "lucide-react";

const SWARASTHANA_INFO = {
  Sa: { code: "S", name: "Shadjam", ratio: "1.000", cents: 0, western: "C", technique: "Open G string / 3rd finger on D string", gamaka: "Fundamental base note (Achala swara)" },
  Ri1: { code: "R1", name: "Suddha Rishabham", ratio: "1.067", cents: 112, western: "C# / Db", technique: "1st finger close to the nut (low 1st finger)", gamaka: "Kampita oscillation oscillating towards R2" },
  Ri2: { code: "R2", name: "Chatusruti Rishabham", ratio: "1.125", cents: 204, western: "D", technique: "1st finger normal position (standard whole step)", gamaka: "Nokku / slight slide from Sa" },
  Ri3: { code: "R3", name: "Shatsruti Rishabham", ratio: "1.200", cents: 316, western: "D# / Eb", technique: "1st finger stretched wide (same pitch as G2)", gamaka: "Vivaradi Melakarta oscillation" },
  Ga1: { code: "G1", name: "Suddha Gandharam", ratio: "1.125", cents: 204, western: "D", technique: "Same pitch as Ri2", gamaka: "Vivaradi raga usage" },
  Ga2: { code: "G2", name: "Sadharana Gandharam", ratio: "1.200", cents: 316, western: "D# / Eb", technique: "2nd finger touching 1st finger (minor 3rd)", gamaka: "Deep Kampita oscillation between R2 and G2" },
  Ga3: { code: "G3", name: "Antara Gandharam", ratio: "1.250", cents: 386, western: "E", technique: "2nd finger wide position (major 3rd)", gamaka: "Sustained pure pitch in Mayamalavagowla/Sankarabharanam" },
  Ma1: { code: "M1", name: "Suddha Madhyamam", ratio: "1.333", cents: 498, western: "F", technique: "3rd finger touching 2nd finger", gamaka: "Jaru slide or gentle Kampita oscillating to Ga" },
  Ma2: { code: "M2", name: "Prati Madhyamam", ratio: "1.406", cents: 590, western: "F#", technique: "3rd finger stretched wide (tritone)", gamaka: "Sharp bright intonation in Kalyani/Panthuvarali" },
  Pa: { code: "P", name: "Panchamam", ratio: "1.500", cents: 702, western: "G", technique: "Open D string / 4th finger on G string", gamaka: "Steady anchor foundation note (Achala swara)" },
  Dha1: { code: "D1", name: "Suddha Dhaivatam", ratio: "1.600", cents: 814, western: "G# / Ab", technique: "1st finger close to nut on higher strings", gamaka: "Kampita vibrating towards D2 / Pa" },
  Dha2: { code: "D2", name: "Chatusruti Dhaivatam", ratio: "1.667", cents: 884, western: "A", technique: "1st finger normal position on higher string", gamaka: "Clear resonant whole-step pitch" },
  Dha3: { code: "D3", name: "Shatsruti Dhaivatam", ratio: "1.800", cents: 1018, western: "A# / Bb", technique: "1st finger stretched wide (same pitch as N2)", gamaka: "Vivaradi Melakarta oscillation" },
  Ni1: { code: "N1", name: "Suddha Nishadham", ratio: "1.667", cents: 884, western: "A", technique: "Same pitch as Dha2", gamaka: "Vivaradi Melakarta oscillation" },
  Ni2: { code: "N2", name: "Kaisiki Nishadham", ratio: "1.800", cents: 1018, western: "A# / Bb", technique: "2nd finger touching 1st finger (minor 7th)", gamaka: "Kampita oscillation between D2 and Ni2" },
  Ni3: { code: "N3", name: "Kakali Nishadham", ratio: "1.875", cents: 1088, western: "B", technique: "2nd finger wide position touching top Sa position", gamaka: "Leading tone pulling smoothly towards Tara Sa" },
  "Sa'": { code: "S'", name: "Tara Sthayi Shadjam", ratio: "2.000", cents: 1200, western: "C (upper)", technique: "3rd finger normal / open upper string", gamaka: "High octave anchor note" },
  Ri: { code: "R", name: "Rishabham", ratio: "1.125", cents: 204, western: "D", technique: "1st finger on string", gamaka: "Standard Rishabham position" },
  Ga: { code: "G", name: "Gandharam", ratio: "1.250", cents: 386, western: "E", technique: "2nd finger on string", gamaka: "Standard Gandharam position" },
  Ma: { code: "M", name: "Madhyamam", ratio: "1.333", cents: 498, western: "F", technique: "3rd finger on string", gamaka: "Standard Madhyamam position" },
  Dha: { code: "D", name: "Dhaivatam", ratio: "1.667", cents: 884, western: "A", technique: "1st finger on higher string", gamaka: "Standard Dhaivatam position" },
  Ni: { code: "N", name: "Nishadham", ratio: "1.875", cents: 1088, western: "B", technique: "2nd finger on higher string", gamaka: "Standard Nishadham position" },
};

const getSwaraMeta = (key) => {
  if (!key) return SWARASTHANA_INFO.Sa;
  return SWARASTHANA_INFO[key] || {
    code: key,
    name: `${key} (Swarasthanam)`,
    ratio: "1.000",
    cents: 0,
    western: "",
    technique: "Standard Carnatic finger position",
    gamaka: "Natural ornamentation",
  };
};

const Analysis = () => {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [ragas, setRagas] = useState({});
  const [selectedRaga, setSelectedRaga] = useState("");
  const [saFreq, setSaFreq] = useState("");
  const [taskProgress, setTaskProgress] = useState(0);
  const [taskStatus, setTaskStatus] = useState("");
  const [activeNote, setActiveNote] = useState(0);
  const [uploadError, setUploadError] = useState("");
  const detailRef = useRef(null);
  const resultsRef = useRef(null);
  const { notify } = useToast();

  useEffect(() => {
    if (result && window.matchMedia("(max-width: 1023px)").matches) {
      resultsRef.current?.scrollIntoView({ block: "start" });
    }
  }, [result]);

  const clearAnalysis = () => {
    setUploadError("");
    setResult(null);
    setActiveNote(0);
  };

  const selectNote = (index) => {
    setActiveNote(index);
    detailRef.current?.focus({ preventScroll: true });
    detailRef.current?.scrollIntoView({ block: "nearest" });
  };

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
      setUploadError("Please select an audio or video file to upload.");
      return;
    }

    if (saFreq && (Number(saFreq) < 60 || Number(saFreq) > 1500)) {
      setUploadError("Enter Sa between 60 and 1500 Hz, or leave it blank for automatic detection.");
      return;
    }
    clearAnalysis();
    setLoading(true);
    setTaskProgress(0);
    setTaskStatus("Uploading...");
    try {
      const data = await uploadPractice(file, {
        raga: selectedRaga || undefined,
        sa: saFreq ? parseFloat(saFreq) : undefined,
        async: true,
        onProgress: (p, s) => {
          setTaskProgress(p);
          if (s) setTaskStatus(s === "processing" ? "Analyzing audio pitch & swaras..." : s);
        },
      });
      setResult(data);
    } catch (error) {
      const msg =
        error?.response?.data?.error ||
        (error?.code === "ECONNABORTED"
          ? "Analysis timed out - try a shorter clip."
          : error?.message || "");
      setUploadError(msg ? `Analysis failed. ${msg}` : "Couldn’t reach the server. Please try again.");
    } finally {
      setLoading(false);
      setTaskProgress(0);
      setTaskStatus("");
    }
  };

  const handleGenerateLesson = async () => {
    if (!file) {
      notify("Please select a file to upload.");
      return;
    }
    setLoading(true);
    try {
      await uploadLesson(file, { lesson_name: "lesson_from_analysis" });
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

  // Build swara details list for display
  const noteList = result?.swarasthanas && result.swarasthanas.length > 0
    ? result.swarasthanas
    : (result?.summary || result?.notes || []).map((item) => {
        const key = typeof item === "string" ? item : item?.swara || item?.variant || "Sa";
        return {
          variant: key,
          swara: key,
          ...getSwaraMeta(key),
        };
      });

  const activeSwaraDetail = noteList[activeNote];
  const breakdownList = result?.swarasthana_breakdown && result.swarasthana_breakdown.length > 0
    ? result.swarasthana_breakdown
    : [];

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-8"
    >
      <section>
        <h2 className="font-display text-3xl font-semibold">Session Analysis</h2>
        <p className="text-secondary mt-1">
          Upload a violin practice recording to view accurate pitch contour, exact Swarasthana
          identification, and Carnatic performance metrics.
        </p>
      </section>

      <Card>
        <CardContent className="flex flex-col gap-4">
          <input
            type="file"
            aria-label="Practice recording"
            accept=".wav,audio/*,video/*"
            disabled={loading}
            onChange={(event) => {
              clearAnalysis();
              setFile(event.target.files[0] || null);
            }}
            className="rounded-2xl border border-subtle bg-card p-3 text-sm text-primary"
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <select
              aria-label="Raga for analysis"
              value={selectedRaga}
              disabled={loading}
              onChange={(event) => {
                clearAnalysis();
                setSelectedRaga(event.target.value);
              }}
              className="rounded-2xl border border-subtle bg-slate-900 text-white px-4 py-3 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-accent"
            >
              <option value="" className="bg-slate-900 text-white">No Raga (General Analysis)</option>
              {Object.keys(ragas).map((name) => (
                <option key={name} value={name} className="bg-slate-900 text-white">
                  {name}
                </option>
              ))}
            </select>
            <input
              type="number"
              step="0.1"
              min="60"
              max="1500"
              aria-label="Sa frequency in Hz"
              inputMode="decimal"
              placeholder="Sa in Hz (optional)"
              value={saFreq}
              disabled={loading}
              onChange={(event) => {
                clearAnalysis();
                setSaFreq(event.target.value);
              }}
              className="rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary"
            />
          </div>
          {uploadError && (
            <p role="alert" className="flex items-start gap-2 text-sm font-medium text-error">
              <AlertCircle size={17} className="mt-0.5 shrink-0" aria-hidden /> {uploadError}
            </p>
          )}
          {loading && (
            <div role="status" className="flex flex-col gap-1.5 py-1">
              <div className="flex justify-between text-xs text-secondary">
                <span>{taskStatus || "Processing audio..."}</span>
                <span>{taskProgress}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-input">
                <div
                  className="h-full bg-accent transition-all duration-300"
                  style={{ width: `${Math.max(5, taskProgress)}%` }}
                />
              </div>
            </div>
          )}
          <div className="grid gap-2 sm:flex sm:gap-3">
            <Button onClick={handleUpload} disabled={loading} className="flex-1">
              {loading ? `Analyzing... ${taskProgress > 0 ? `${taskProgress}%` : ""}` : "Analyze Audio / Video"}
            </Button>
            <Button variant="secondary" onClick={handleGenerateLesson} disabled={loading}>
              {loading ? "Processing..." : "Generate Lesson"}
            </Button>
          </div>
        </CardContent>
      </Card>

      <div ref={resultsRef} className="grid scroll-mt-4 gap-6 lg:grid-cols-2">
        {/* Pitch Contour */}
        <Card>
          <CardContent>
            <h3 className="text-lg font-semibold flex items-center gap-2">
              <Sparkles size={18} className="text-accent" /> Pitch Contour
            </h3>
            <p className="text-xs text-secondary mt-0.5">
              Pitch in Hz over time. Gaps show pauses or unclear notes.
            </p>
            <div className="mt-4 h-52 min-w-0 sm:h-64">
              {loading ? (
                <div className="h-full w-full rounded-2xl border border-subtle bg-card flex items-center justify-center text-sm text-secondary">
                  Extracting pitch contour...
                </div>
              ) : chartData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <XAxis dataKey="index" hide />
                    <YAxis width={44} tick={{ fontSize: 11 }} stroke="var(--text-secondary)" domain={["auto", "auto"]} />
                    <Tooltip
                      formatter={(val) => [`${Math.round(val)} Hz`, "Pitch"]}
                      labelFormatter={() => "Time"}
                      contentStyle={{ backgroundColor: "#1e293b", borderColor: "#334155", color: "#fff", borderRadius: "12px" }}
                    />
                    <Line
                      type="monotone"
                      dataKey="value"
                      stroke="#34d399"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full w-full rounded-2xl border border-subtle bg-card flex items-center justify-center text-sm text-secondary">
                  Upload an audio or video file to view pitch contour
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Swara & Swarasthana Sequence */}
        <Card>
          <CardContent className="space-y-4">
            <h3 className="text-lg font-semibold flex items-center gap-2">
              <Music size={18} className="text-accent" /> Detected Swara Sequence & Swarasthanas
            </h3>
            <p className="text-sm text-secondary">
              Tap a note to see its pitch, tuning and violin fingering.
            </p>

            {loading ? (
              <div className="h-10 w-full rounded-2xl border border-subtle bg-card animate-pulse" />
            ) : noteList.length > 0 ? (
              <div role="group" aria-label="Detected notes in order" className="flex max-h-48 flex-wrap gap-1 overflow-y-auto p-1 sm:gap-2">
                {noteList.map((item, i) => (
                  <button
                    key={i}
                    type="button"
                    aria-pressed={activeNote === i}
                    aria-controls="note-details"
                    onClick={() => selectNote(i)}
                    className={`flex min-h-12 min-w-11 flex-col items-center justify-center rounded-xl border px-1.5 py-1 transition sm:min-w-14 ${
                      activeNote === i
                        ? "border-transparent bg-accent text-white"
                        : "border-subtle bg-card text-primary hover:bg-hover"
                    }`}
                  >
                    <span className="font-bold">{item.swara || item.variant}</span>
                    {item.code && <span className="text-xs opacity-80">{item.code}</span>}
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-sm text-secondary italic">
                {result ? "No clear notes detected. Try a louder recording with less background noise."
                  : "Upload a recording to see the notes in order."}
              </p>
            )}

            <div className="grid grid-cols-2 gap-4 pt-2 border-t border-subtle">
              <div>
                <p className="text-xs text-secondary">{selectedRaga ? "Accuracy Score" : "Notes detected"}</p>
                <p className="text-2xl font-bold text-primary mt-0.5">
                  {result && !selectedRaga ? noteList.length : typeof result?.accuracy === "number" ? `${result.accuracy}%` : "--"}
                </p>
              </div>
              <div>
                <p className="text-xs text-secondary">Tonic Sa</p>
                <p className="text-sm font-semibold text-primary mt-1">
                  {result?.sa_freq ? `${Math.round(result.sa_freq)} Hz` : "220 Hz (Default)"}
                </p>
                <p className="text-[11px] text-muted">
                  {result?.sa_source === "estimated"
                    ? "Auto-detected"
                    : result?.sa_source === "given"
                    ? "Custom input"
                    : "Standard A3"}
                </p>
              </div>
            </div>

            {result?.feedback && (
              <div role="status" className="rounded-2xl border border-subtle bg-card p-3 text-xs text-secondary">
                <span className="sr-only">Analysis complete. </span>
                {result.feedback}
              </div>
            )}

            {result?.out_of_bounds && result.out_of_bounds.length > 0 && (
              <div className="rounded-2xl border border-error/50 bg-error/10 p-3 text-xs text-error">
                <p className="font-semibold">Out-of-raga notes detected:</p>
                <p>{result.out_of_bounds.map(([swara, count]) => `${swara} (${count}x)`).join(", ")}</p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Detailed Swarasthana Lakshana Inspector */}
      {activeSwaraDetail && (
        <section id="note-details" ref={detailRef} tabIndex={-1} aria-label="Selected note details" className="scroll-my-3 rounded-2xl border border-subtle bg-card shadow-card">
          <CardContent className="sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-subtle pb-4">
              <div className="flex items-center gap-3">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-accent text-white font-bold text-xl shadow-md">
                  {activeSwaraDetail.swara || activeSwaraDetail.variant}
                </div>
                <div>
                  <h4 aria-live="polite" className="text-xl font-bold text-primary">
                    {activeSwaraDetail.name || getSwaraMeta(activeSwaraDetail.variant || activeSwaraDetail.swara).name}
                  </h4>
                  <p className="text-xs text-secondary">
                    Carnatic Swarasthanam • Western pitch:{" "}
                    <span className="font-semibold text-accent">
                      {activeSwaraDetail.western || getSwaraMeta(activeSwaraDetail.variant || activeSwaraDetail.swara).western}
                    </span>
                  </p>
                </div>
              </div>
              <Badge variant="accent" className="text-xs">
                Just Intonation: {activeSwaraDetail.ratio_str || getSwaraMeta(activeSwaraDetail.variant || activeSwaraDetail.swara).ratio}
              </Badge>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-4 mt-4 text-xs">
              <div className="rounded-xl border border-subtle bg-card p-3">
                <p className="text-secondary">Detected Frequency</p>
                <p className="text-base font-bold text-primary mt-1">
                  {activeSwaraDetail.detected_freq ? `${activeSwaraDetail.detected_freq} Hz` : "--"}
                </p>
              </div>
              <div className="rounded-xl border border-subtle bg-card p-3">
                <p className="text-secondary">Exact Swarasthana Pitch</p>
                <p className="text-base font-bold text-primary mt-1">
                  {activeSwaraDetail.exact_freq ? `${activeSwaraDetail.exact_freq} Hz` : "--"}
                </p>
              </div>
              <div className="rounded-xl border border-subtle bg-card p-3">
                <p className="text-secondary">Cents Offset</p>
                <p className={`text-base font-bold mt-1 ${
                  Math.abs(activeSwaraDetail.cents_offset || 0) <= 15
                    ? "text-success"
                    : Math.abs(activeSwaraDetail.cents_offset || 0) <= 30
                    ? "text-warning"
                    : "text-error"
                }`}>
                  {typeof activeSwaraDetail.cents_offset === "number"
                    ? `${activeSwaraDetail.cents_offset > 0 ? "+" : ""}${activeSwaraDetail.cents_offset} cents`
                    : "0.0 cents"}
                </p>
              </div>
              <div className="rounded-xl border border-subtle bg-card p-3">
                <p className="text-secondary">Theoretical Cents</p>
                <p className="text-base font-bold text-primary mt-1">
                  {getSwaraMeta(activeSwaraDetail.variant || activeSwaraDetail.swara).cents} cents
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4 text-xs">
              <div className="rounded-xl border border-subtle bg-card p-3.5">
                <p className="font-semibold text-primary flex items-center gap-1.5">
                  <CheckCircle2 size={14} className="text-accent" /> Violin Technique & Fingering
                </p>
                <p className="text-secondary mt-1">
                  {activeSwaraDetail.technique || getSwaraMeta(activeSwaraDetail.variant || activeSwaraDetail.swara).technique}
                </p>
              </div>
              <div className="rounded-xl border border-subtle bg-card p-3.5">
                <p className="font-semibold text-primary flex items-center gap-1.5">
                  <Sparkles size={14} className="text-accent" /> Gamaka & Ornamentation
                </p>
                <p className="text-secondary mt-1">
                  {activeSwaraDetail.gamaka || getSwaraMeta(activeSwaraDetail.variant || activeSwaraDetail.swara).gamaka}
                </p>
              </div>
            </div>
          </CardContent>
        </section>
      )}

      {/* Full Swarasthanas Distribution Table */}
      {breakdownList.length > 0 && (
        <Card>
          <CardContent>
            <h3 className="text-lg font-semibold flex items-center gap-2">
              <Info size={18} className="text-accent" /> Complete Swarasthana Breakdown
            </h3>
            <p className="text-xs text-secondary mt-0.5">
              Comprehensive analysis of all swarasthanas performed in this recording
            </p>

            <div className="mt-4 overflow-x-auto">
              <table className="swara-breakdown w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-subtle text-secondary">
                    <th className="py-2.5 px-3">Swara / Code</th>
                    <th className="py-2.5 px-3">Swarasthana Name</th>
                    <th className="py-2.5 px-3">Western Pitch</th>
                    <th className="py-2.5 px-3">Count & %</th>
                    <th className="py-2.5 px-3">Avg Intonation</th>
                    <th className="py-2.5 px-3">Violin Technique</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-subtle">
                  {breakdownList.map((row, i) => (
                    <tr
                      key={row.variant || i}
                      onClick={() => {
                        const index = noteList.findIndex(note => note.variant === row.variant);
                        if (index >= 0) selectNote(index);
                      }}
                      className="hover:bg-hover transition cursor-pointer"
                    >
                      <td className="py-2.5 px-3 font-bold text-accent">
                        <button type="button" aria-controls="note-details" className="underline underline-offset-2">{row.code || row.variant}</button>
                      </td>
                      <td className="py-2.5 px-3 font-medium text-primary">
                        {row.name}
                      </td>
                      <td data-label="Western pitch" className="py-2.5 px-3 text-secondary">
                        {row.western || "--"}
                      </td>
                      <td data-label="Count" className="py-2.5 px-3 font-medium">
                        {row.count} ({row.percentage}%)
                      </td>
                      <td data-label="Avg. intonation" className="py-2.5 px-3">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                          Math.abs(row.avg_cents_offset || 0) <= 15
                            ? "bg-success/20 text-success"
                            : Math.abs(row.avg_cents_offset || 0) <= 30
                            ? "bg-warning/20 text-warning"
                            : "bg-error/20 text-error"
                        }`}>
                          {row.avg_cents_offset > 0 ? "+" : ""}{row.avg_cents_offset}c
                        </span>
                      </td>
                      <td data-label="Technique" className="py-2.5 px-3 text-secondary md:max-w-xs">
                        {row.technique || "--"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </motion.div>
  );
};

export default Analysis;
