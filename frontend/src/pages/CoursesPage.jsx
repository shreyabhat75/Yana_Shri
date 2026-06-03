import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import { BookOpen, CheckCircle2, Lock, PlayCircle, Sparkles } from "lucide-react";
import { Card, CardContent } from "../components/ui/card.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Button } from "../components/ui/button.jsx";
import { getCourses } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";

const statusBadge = (chapter) => {
  if (chapter.completed) return <Badge variant="success">Completed</Badge>;
  if (chapter.quiz_passed || chapter.practice_completed) return <Badge variant="warning">In Progress</Badge>;
  if (chapter.video_completed) return <Badge variant="aurora">Quiz Time</Badge>;
  return <Badge variant="neutral">Not started</Badge>;
};

const CoursesPage = () => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const { notify } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const result = await getCourses();
      setData(result);
    } catch (err) {
      notify("Backend offline");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const chapters = data?.chapters || [];
  const progress = data?.progress;
  const decorated = progress?.chapters || [];
  const decoratedById = new Map(decorated.map((c) => [c.id, c]));

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-8"
    >
      <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-white/60">📚 Course</p>
          <h2 className="font-display text-3xl font-semibold">
            {data?.course_name || "Loading course..."}
          </h2>
          <p className="max-w-2xl text-sm text-white/60">
            {data?.description ||
              "Each chapter unlocks the next. Watch the video, pass the quiz, complete the practice."}
          </p>
        </div>
        {progress && (
          <div className="flex flex-col gap-2">
            <div className="flex items-baseline gap-2">
              <span className="text-sm text-white/60">Course completion</span>
              <span className="text-2xl font-semibold text-aurora-400">
                {progress.completion_percent}%
              </span>
            </div>
            <div className="h-2 w-64 overflow-hidden rounded-full bg-white/10">
              <div
                className="h-full bg-gradient-to-r from-aurora-400 to-ember-500"
                style={{ width: `${progress.completion_percent}%` }}
              />
            </div>
            <p className="text-xs text-white/50">
              {progress.completed_chapters} of {progress.total_chapters} chapters
            </p>
          </div>
        )}
      </section>

      {progress?.achievements?.length > 0 && (
        <section className="flex flex-wrap gap-2">
          <p className="text-sm text-white/60">Badges:</p>
          {progress.achievements.map((badge) => (
            <Badge key={badge.id} variant="success">
              {badge.icon} {badge.label}
            </Badge>
          ))}
        </section>
      )}

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {chapters.map((chapter) => {
          const state = decoratedById.get(chapter.id) || {};
          const locked = state.unlocked === false;
          return (
            <Card
              key={chapter.id}
              className={locked ? "opacity-60" : ""}
            >
              <CardContent className="flex h-full flex-col gap-4">
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-xs uppercase tracking-wide text-white/40">
                      Chapter {chapter.id}
                    </p>
                    <h3 className="font-display text-xl font-semibold">
                      {chapter.title}
                    </h3>
                  </div>
                  {statusBadge(state)}
                </div>
                <p className="text-sm text-white/60">{chapter.summary}</p>
                <div className="flex flex-wrap gap-2 text-xs text-white/50">
                  <span>🎥 {chapter.video_duration_seconds || "--"}s</span>
                  <span>📝 {chapter.quiz_count} questions</span>
                  <span>🎻 {chapter.practice_swaras?.join(" ")}</span>
                </div>
                <div className="mt-auto">
                  {locked ? (
                    <Button variant="secondary" disabled>
                      <Lock className="mr-2 h-4 w-4" /> Locked
                    </Button>
                  ) : (
                    <Link to={`/courses/${chapter.id}`}>
                      <Button>
                        {state.completed ? (
                          <>
                            <CheckCircle2 className="mr-2 h-4 w-4" /> Review
                          </>
                        ) : state.video_completed ? (
                          <>
                            <Sparkles className="mr-2 h-4 w-4" /> Continue
                          </>
                        ) : (
                          <>
                            <PlayCircle className="mr-2 h-4 w-4" /> Start Chapter
                          </>
                        )}
                      </Button>
                    </Link>
                  )}
                </div>
              </CardContent>
            </Card>
          );
        })}
        {chapters.length === 0 && !loading && (
          <Card>
            <CardContent className="space-y-2 text-center text-white/60">
              <BookOpen className="mx-auto h-8 w-8" />
              <p>No chapters yet. Use the admin panel to add the first one.</p>
            </CardContent>
          </Card>
        )}
      </section>
    </motion.div>
  );
};

export default CoursesPage;
