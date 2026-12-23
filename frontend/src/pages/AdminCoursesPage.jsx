import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Plus, Trash2, Save, Upload, RefreshCcw } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { Badge } from "../components/ui/badge.jsx";
import {
  adminDeleteChapter,
  adminListCourses,
  adminUpsertChapter,
  adminUploadVideo,
  adminZipList,
  adminSetZipVideo,
} from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";

const blankQuestion = (type = "mcq") => ({
  id: `q${Date.now().toString().slice(-5)}`,
  type,
  question: "",
  options: type === "mcq" || type === "raga" ? ["", "", "", ""] : undefined,
  answer: type === "mcq" || type === "raga" ? "" : type === "truefalse" ? true : undefined,
  pairs: type === "match_swara" ? [["Sa", ""], ["Ri", ""]] : undefined,
  matchAnswer: type === "match_swara" ? {} : undefined,
});

const AdminCoursesPage = () => {
  const { notify } = useToast();
  const [course, setCourse] = useState(null);
  const [loading, setLoading] = useState(false);
  const [zipVideos, setZipVideos] = useState([]);
  const [zipLoading, setZipLoading] = useState(false);
  const [draftChapter, setDraftChapter] = useState({
    id: "",
    title: "",
    summary: "",
    video: "",
    video_zip_entry: "",
    video_duration_seconds: 240,
    quiz: [blankQuestion("mcq")],
    practice: { swaras: ["Sa", "Ri", "Ga", "Ma", "Pa"], target_accuracy: 70 },
  });
  const [uploadStatus, setUploadStatus] = useState("");

  const refresh = async () => {
    setLoading(true);
    try {
      const data = await adminListCourses();
      setCourse(data);
    } catch (err) {
      if (err?.response?.status === 401) {
        notify("Admin authentication required — please log in with an admin account.");
      } else if (err?.response?.status === 403) {
        notify("Access denied — administrator privileges required.");
      } else {
        notify("Failed to connect to course management service.");
      }
    } finally {
      setLoading(false);
    }
  };

  const loadZipVideos = async () => {
    setZipLoading(true);
    try {
      const data = await adminZipList();
      setZipVideos(data.videos || []);
      notify(`Found ${data.count} videos in Course.zip`);
    } catch (err) {
      notify("Failed to load zip videos");
    } finally {
      setZipLoading(false);
    }
  };

  const handleSetZipVideo = async (chapterId, entry) => {
    try {
      const result = await adminSetZipVideo(chapterId, entry);
      notify(entry ? "Zip video linked" : "Zip video removed");
      await refresh();
    } catch (err) {
      notify("Failed to set zip video");
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const updateDraft = (patch) => setDraftChapter((prev) => ({ ...prev, ...patch }));

  const updatePractice = (patch) =>
    setDraftChapter((prev) => ({ ...prev, practice: { ...prev.practice, ...patch } }));

  const updateQuestion = (index, patch) =>
    setDraftChapter((prev) => {
      const quiz = [...(prev.quiz || [])];
      quiz[index] = { ...quiz[index], ...patch };
      return { ...prev, quiz };
    });

  const addQuestion = () =>
    setDraftChapter((prev) => ({ ...prev, quiz: [...(prev.quiz || []), blankQuestion("mcq")] }));

  const removeQuestion = (index) =>
    setDraftChapter((prev) => {
      const quiz = [...(prev.quiz || [])];
      quiz.splice(index, 1);
      return { ...prev, quiz };
    });

  const handleUploadVideo = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploadStatus("Uploading...");
    try {
      const result = await adminUploadVideo(file);
      updateDraft({ video: result.filename });
      setUploadStatus(`Saved as ${result.filename}`);
      notify(`Video saved: ${result.filename}`);
    } catch (err) {
      setUploadStatus("Upload failed");
      notify("Upload failed");
    }
  };

  const handleSaveChapter = async () => {
    const id = parseInt(draftChapter.id, 10);
    if (!id) {
      notify("Chapter id is required");
      return;
    }
    if (!draftChapter.title) {
      notify("Title is required");
      return;
    }
    const normalizedQuiz = (draftChapter.quiz || []).map((q) => {
      if (q.type === "match_swara") {
        const answer = {};
        (q.pairs || []).forEach(([key, value]) => {
          answer[key] = value;
        });
        return { ...q, answer };
      }
      return q;
    });

    const payload = {
      ...draftChapter,
      id,
      quiz: normalizedQuiz,
    };
    try {
      const result = await adminUpsertChapter(payload);
      notify(result.replaced ? "Chapter updated" : "Chapter created");
      await refresh();
    } catch (err) {
      notify("Save failed");
    }
  };

  const handleDelete = async (chapterId) => {
    try {
      await adminDeleteChapter(chapterId);
      notify("Chapter deleted");
      await refresh();
    } catch (err) {
      notify("Delete failed");
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-8"
    >
      <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-secondary">Admin · Course Management</p>
          <h2 className="font-display text-3xl font-semibold">Edit course content</h2>
          <p className="text-sm text-secondary">
            Upload videos, write quiz questions, and define practice swaras.
          </p>
        </div>
        <Button variant="secondary" onClick={refresh} disabled={loading}>
          <RefreshCcw className="mr-2 h-4 w-4" /> Reload
        </Button>
      </section>

      <Card>
        <CardContent className="space-y-4">
          <h3 className="text-lg font-semibold">Existing chapters</h3>
          <div className="grid gap-2">
            {(course?.chapters || []).map((chapter) => (
              <div
                key={chapter.id}
                className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between rounded-2xl border border-subtle bg-card px-4 py-3"
              >
                <div>
                  <p className="font-semibold">
                    Chapter {chapter.id}: {chapter.title}
                  </p>
                  <p className="text-xs text-muted">
                    {(chapter.quiz || []).length} questions · video: {chapter.video || "(none)"}
                  </p>
                </div>
                <div className="flex shrink-0 justify-between gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setDraftChapter({
                        id: String(chapter.id),
                        title: chapter.title,
                        summary: chapter.summary,
                        video: chapter.video,
                        video_duration_seconds: chapter.video_duration_seconds,
                        quiz: (chapter.quiz || []).map((q) =>
                          q.type === "match_swara"
                            ? { ...q, pairs: q.pairs || Object.keys(q.answer || {}).map((k) => [k, q.answer[k]]) }
                            : q
                        ),
                        practice: chapter.practice || { swaras: ["Sa", "Ri"], target_accuracy: 70 },
                      });
                      document.getElementById("chapter-editor")?.scrollIntoView({ block: "start" });
                    }}
                  >
                    Edit
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Delete chapter ${chapter.id}`}
                    onClick={() => handleDelete(chapter.id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            ))}
            {(!course?.chapters || course.chapters.length === 0) && (
              <p className="text-sm text-secondary">No chapters yet.</p>
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="space-y-4">
          <h3 id="chapter-editor" className="scroll-mt-4 text-lg font-semibold">Add / update chapter</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-sm">
              <span className="text-secondary">Chapter ID</span>
              <input
                type="number"
                value={draftChapter.id}
                onChange={(e) => updateDraft({ id: e.target.value })}
                className="w-full rounded-lg border border-subtle bg-card px-3 py-2"
              />
            </label>
            <label className="space-y-1 text-sm">
              <span className="text-secondary">Title</span>
              <input
                type="text"
                value={draftChapter.title}
                onChange={(e) => updateDraft({ title: e.target.value })}
                className="w-full rounded-lg border border-subtle bg-card px-3 py-2"
              />
            </label>
            <label className="space-y-1 text-sm sm:col-span-2">
              <span className="text-secondary">Summary</span>
              <textarea
                value={draftChapter.summary}
                onChange={(e) => updateDraft({ summary: e.target.value })}
                rows={2}
                className="w-full rounded-lg border border-subtle bg-card px-3 py-2"
              />
            </label>
            <label className="space-y-1 text-sm">
              <span className="text-secondary">Video filename</span>
              <input
                type="text"
                value={draftChapter.video}
                onChange={(e) => updateDraft({ video: e.target.value })}
                className="w-full rounded-lg border border-subtle bg-card px-3 py-2"
              />
            </label>
            <label className="space-y-1 text-sm">
              <span className="text-secondary">Video duration (s)</span>
              <input
                type="number"
                value={draftChapter.video_duration_seconds}
                onChange={(e) =>
                  updateDraft({ video_duration_seconds: parseInt(e.target.value, 10) || 0 })
                }
                className="w-full rounded-lg border border-subtle bg-card px-3 py-2"
              />
            </label>
            <div className="space-y-1 text-sm sm:col-span-2">
              <span className="text-secondary">Upload video</span>
              <input
                type="file"
                aria-label="Upload chapter video"
                accept="video/mp4,video/quicktime,video/webm"
                onChange={handleUploadVideo}
                className="block w-full text-sm"
              />
              {uploadStatus && <p className="text-xs text-muted">{uploadStatus}</p>}
            </div>

            {zipVideos.length > 0 && (
              <div className="space-y-1 text-sm sm:col-span-2">
                <span className="text-secondary">Or pick from Course.zip ({zipVideos.length} videos)</span>
                <select
                  value={draftChapter.video_zip_entry || ""}
                  onChange={(e) => {
                    updateDraft({ video_zip_entry: e.target.value });
                    handleSetZipVideo(parseInt(draftChapter.id, 10), e.target.value || null);
                  }}
                  className="w-full rounded-lg border border-subtle bg-card px-3 py-2 text-sm"
                >
                  <option value="">-- Select zip entry --</option>
                  {zipVideos.map((v) => (
                    <option key={v.entry} value={v.entry}>
                      {v.entry} ({v.size_mb} MB)
                    </option>
                  ))}
                </select>
                <p className="text-xs text-muted">Selecting a zip entry auto-links it to this chapter.</p>
              </div>
            )}

            {zipVideos.length === 0 && (
              <div className="space-y-1 text-sm sm:col-span-2">
                <span className="text-secondary">Load Course.zip entries</span>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={loadZipVideos}
                  disabled={zipLoading}
                >
                  {zipLoading ? "Loading..." : "Load from Course.zip"}
                </Button>
              </div>
            )}
          </div>

          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="font-semibold">Quiz questions</h4>
              <Button size="sm" variant="secondary" onClick={addQuestion}>
                <Plus className="mr-1 h-3 w-3" /> Add question
              </Button>
            </div>
            {(draftChapter.quiz || []).map((q, index) => (
              <div
                key={`${q.id}-${index}`}
                className="space-y-2 rounded-2xl border border-subtle bg-card p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <select
                    value={q.type}
                    onChange={(e) => {
                      const next = e.target.value;
                      updateQuestion(index, blankQuestion(next));
                    }}
                    className="rounded-lg border border-subtle bg-card px-2 py-1 text-sm"
                  >
                    <option value="mcq">Multiple Choice</option>
                    <option value="truefalse">True / False</option>
                    <option value="match_swara">Match Swara</option>
                    <option value="raga">Raga</option>
                  </select>
                  <Button size="sm" variant="ghost" aria-label={`Delete question ${index + 1}`} onClick={() => removeQuestion(index)}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
                <input
                  type="text"
                  placeholder="Question text"
                  value={q.question}
                  onChange={(e) => updateQuestion(index, { question: e.target.value })}
                  className="w-full rounded-lg border border-subtle bg-card px-3 py-2 text-sm"
                />
                {(q.type === "mcq" || q.type === "raga") && (
                  <div className="space-y-2">
                    {(q.options || []).map((opt, optIndex) => (
                      <div key={optIndex} className="flex gap-2">
                        <input
                          type="text"
                          value={opt}
                          onChange={(e) => {
                            const options = [...(q.options || [])];
                            options[optIndex] = e.target.value;
                            updateQuestion(index, { options });
                          }}
                          className="flex-1 rounded-lg border border-subtle bg-card px-3 py-1 text-sm"
                        />
                      </div>
                    ))}
                    <input
                      type="text"
                      placeholder="Correct answer (must match one of the options)"
                      value={q.answer || ""}
                      onChange={(e) => updateQuestion(index, { answer: e.target.value })}
                      className="w-full rounded-lg border border-subtle bg-card px-3 py-1 text-sm"
                    />
                  </div>
                )}
                {q.type === "truefalse" && (
                  <select
                    value={String(q.answer)}
                    onChange={(e) => updateQuestion(index, { answer: e.target.value === "true" })}
                    className="rounded-lg border border-subtle bg-card px-2 py-1 text-sm"
                  >
                    <option value="true">True</option>
                    <option value="false">False</option>
                  </select>
                )}
                {q.type === "match_swara" && (
                  <div className="space-y-2">
                    {(q.pairs || []).map(([k, v], pairIndex) => (
                      <div key={pairIndex} className="grid gap-2 sm:flex">
                        <input
                          type="text"
                          value={k}
                          onChange={(e) => {
                            const pairs = [...(q.pairs || [])];
                            pairs[pairIndex] = [e.target.value, v];
                            updateQuestion(index, { pairs });
                          }}
                          className="w-full rounded-lg border border-subtle bg-card px-2 py-1 text-sm sm:w-20"
                        />
                        <input
                          type="text"
                          value={v}
                          onChange={(e) => {
                            const pairs = [...(q.pairs || [])];
                            pairs[pairIndex] = [k, e.target.value];
                            updateQuestion(index, { pairs });
                          }}
                          className="flex-1 rounded-lg border border-subtle bg-card px-2 py-1 text-sm"
                        />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <div className="space-y-2">
            <h4 className="font-semibold">Practice</h4>
            <input
              type="text"
              placeholder="Swaras (comma-separated)"
              value={(draftChapter.practice?.swaras || []).join(", ")}
              onChange={(e) =>
                updatePractice({
                  swaras: e.target.value
                    .split(",")
                    .map((s) => s.trim())
                    .filter(Boolean),
                })
              }
              className="w-full rounded-lg border border-subtle bg-card px-3 py-2 text-sm"
            />
            <label className="flex items-center gap-2 text-sm text-secondary">
              Target accuracy %
              <input
                type="number"
                value={draftChapter.practice?.target_accuracy || 70}
                onChange={(e) =>
                  updatePractice({ target_accuracy: parseInt(e.target.value, 10) || 70 })
                }
                className="w-20 rounded-lg border border-subtle bg-card px-2 py-1 text-sm"
              />
            </label>
          </div>

          <div className="grid sm:flex sm:justify-end">
            <Button onClick={handleSaveChapter}>
              <Save className="mr-2 h-4 w-4" /> Save chapter
            </Button>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
};

export default AdminCoursesPage;
