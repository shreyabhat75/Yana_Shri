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
  if (chapter.quiz_passed) return <Badge variant="success">Quiz passed {chapter.quiz_score}% - Practice pending</Badge>;
  if (chapter.quiz_score != null) return <Badge variant="warning">Quiz {chapter.quiz_score}% - Retry quiz</Badge>;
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
      notify("Couldn’t load courses. Please try again.");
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
          <p className="text-secondary">📚 Course</p>
          <h2 className="font-display text-3xl font-semibold">
            {data?.course_name || "Loading course..."}
          </h2>
          <p className="max-w-2xl text-sm text-secondary">
            {data?.description ||
              "Each chapter unlocks the next. Watch the video, pass the quiz, complete the practice."}
          </p>
        </div>
        {progress && (
          <div className="flex w-full flex-col gap-2 lg:w-64 lg:shrink-0">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <span className="text-sm text-secondary">Course completion</span>
              <span className="text-2xl font-semibold text-accent">
                {progress.completion_percent}%
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-hover">
              <div
                className="h-full bg-gradient-to-r from-aurora-400 to-ember-500"
                style={{ width: `${progress.completion_percent}%` }}
              />
            </div>
            <p className="text-xs text-muted">
              {progress.completed_chapters} of {progress.total_chapters} chapters
            </p>
          </div>
        )}
      </section>

      {progress?.achievements?.length > 0 && (
        <section className="flex flex-wrap gap-2">
          <p className="text-sm text-secondary">Badges:</p>
          {progress.achievements.map((badge) => (
            <Badge key={badge.id} variant="success">
              {badge.icon} {badge.label}
            </Badge>
          ))}
        </section>
      )}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {chapters.map((chapter) => {
          const state = decoratedById.get(chapter.id) || {};
          const locked = state.unlocked === false;
          return (
            <Card
              key={chapter.id}
              className={locked ? "bg-hover" : ""}
            >
              <CardContent className="flex h-full flex-col gap-4">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs uppercase tracking-wide text-muted">Chapter {chapter.id}</p>
                    {statusBadge(state)}
                  </div>
                  <h3 className="font-display text-xl font-semibold">{chapter.title}</h3>
                </div>
                <p className="text-sm text-secondary">{chapter.summary}</p>
                <div className="flex flex-wrap gap-2 text-xs text-muted">
                  <span>🎥 {chapter.video_duration_seconds || "--"}s</span>
                  <span>📝 {chapter.quiz_count} questions</span>
                  <span>🎻 {chapter.practice_swaras?.join(" ")}</span>
                </div>
                <div className="mt-auto">
                  {locked ? (
                    <Button className="w-full sm:w-auto" variant="secondary" disabled>
                      <Lock className="mr-2 h-4 w-4" /> Locked
                    </Button>
                  ) : (
                    <Button asChild className="w-full sm:w-auto">
                      <Link to={`/courses/${chapter.id}`}>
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
                      </Link>
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          );
        })}
        {chapters.length === 0 && !loading && (
          <Card>
            <CardContent className="space-y-2 text-center text-secondary">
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
