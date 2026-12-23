import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Button } from "../components/ui/button.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import { fetchLessons, uploadLesson, startSession } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import { useNavigate } from "react-router-dom";

const UploadLesson = () => {
  const [file, setFile] = useState(null);
  const [lessonName, setLessonName] = useState("custom_lesson");
  const [raga, setRaga] = useState("unknown");
  const [saInput, setSaInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [lessons, setLessons] = useState([]);
  const { notify } = useToast();
  const navigate = useNavigate();

  const loadLessons = async () => {
    try {
      const data = await fetchLessons();
      setLessons(data || []);
    } catch (error) {
      notify("Couldn’t load lessons. Please try again.");
    }
  };

  useEffect(() => {
    loadLessons();
  }, []);

  const handleUpload = async () => {
    if (!file) {
      notify("Please select a tutorial file.");
      return;
    }

    setLoading(true);
    try {
      const data = await uploadLesson(file, {
        lesson_name: lessonName,
        raga,
        sa: saInput ? parseFloat(saInput) : undefined,
      });
      notify("Lesson generated and added to Courses catalogue!");
      setLessons((prev) => [data, ...prev]);
    } catch (error) {
      notify("Failed to upload lesson. Ensure you are logged in as Admin.");
    } finally {
      setLoading(false);
    }
  };

  const handlePractice = async (lesson) => {
    try {
      await startSession(lesson.lesson_name);
      notify("Lesson loaded for practice");
      navigate("/practice");
    } catch (error) {
      notify("Backend offline");
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-8"
    >
      <section>
        <h2 className="font-display text-3xl font-semibold text-primary">Upload Lesson</h2>
        <p className="text-secondary">
          Upload a tutorial recording to generate structured swara exercises, quizzes, and course chapters.
        </p>
      </section>

      <Card>
        <CardContent className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
          <div className="space-y-3">
            <input
              type="file"
              aria-label="Tutorial recording"
              accept="video/*,audio/*"
              onChange={(event) => setFile(event.target.files[0])}
              className="w-full rounded-2xl border border-subtle bg-input p-3 text-secondary"
            />
            <div className="grid gap-3 sm:grid-cols-3">
              <input
                value={lessonName}
                onChange={(event) => setLessonName(event.target.value)}
                aria-label="Lesson name"
                placeholder="Lesson name"
                className="rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary"
              />
              <input
                value={raga}
                onChange={(event) => setRaga(event.target.value)}
                aria-label="Raga"
                placeholder="Raga (optional)"
                className="rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary"
              />
              <input
                value={saInput}
                onChange={(event) => setSaInput(event.target.value)}
                aria-label="Tonic Sa in Hz"
                inputMode="decimal"
                placeholder="Sa in Hz (optional)"
                className="rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary"
              />
            </div>
          </div>
          <div className="flex flex-col justify-between gap-3 rounded-2xl border border-subtle bg-card p-4">
            <div>
              <p className="text-sm text-secondary">Supported formats</p>
              <p className="text-lg font-semibold text-primary">MP4, MOV, WAV, MP3</p>
              <p className="text-xs text-muted">
                Extracts pitch contour, generates quiz & practice, and adds into Courses.
              </p>
            </div>
            <Button onClick={handleUpload} disabled={loading}>
              {loading ? "Analyzing & Generating..." : "Generate & Add to Courses"}
            </Button>
          </div>
        </CardContent>
      </Card>

      <section className="space-y-4">
        <h3 className="text-lg font-semibold text-primary">Generated Lessons</h3>
        <div className="grid gap-4 lg:grid-cols-2">
          {lessons.length === 0 ? (
            <Card>
              <CardContent className="text-sm text-secondary">
                No lessons generated yet.
              </CardContent>
            </Card>
          ) : (
            lessons.map((lesson) => (
              <Card key={lesson.lesson_name}>
                <CardContent className="space-y-3">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <h4 className="text-lg font-semibold text-primary">{lesson.lesson_name}</h4>
                      <p className="text-xs text-muted">
                        Raga: {lesson.raga} {lesson.chapter_id ? `• Chapter ${lesson.chapter_id}` : ""}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2 sm:shrink-0">
                      {lesson.chapter_id ? (
                        <Button
                          size="sm"
                          onClick={() => navigate(`/courses/${lesson.chapter_id}`)}
                        >
                          View in Courses
                        </Button>
                      ) : null}
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => handlePractice(lesson)}
                      >
                        Practice
                      </Button>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {(lesson.swaras || []).slice(0, 10).map((swara, index) => (
                      <Badge key={`${lesson.lesson_name}-${swara}-${index}`} variant="neutral">
                        {swara}
                      </Badge>
                    ))}
                    {(lesson.swaras || []).length > 10 ? (
                      <Badge variant="neutral">+{lesson.swaras.length - 10} more</Badge>
                    ) : null}
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      </section>
    </motion.div>
  );
};

export default UploadLesson;
