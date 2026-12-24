import { useEffect, useMemo, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  ChevronRight,
  Lock,
  Music,
  Sparkles,
  Video as VideoIcon,
  Award,
  Play,
} from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Badge } from "../components/ui/badge.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import {
  API_BASE,
  completePractice,
  completeVideo,
  getCourse,
  getCourses,
  practiceStep,
  startSession,
  submitQuiz,
} from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";
import useReferenceTone from "../hooks/useReferenceTone.js";
import useCalibration from "../hooks/useCalibration.js";
import useProgress from "../hooks/useProgress.js";
import useAudioRecorder from "../hooks/useAudioRecorder.js";

const StepHeader = ({ icon: Icon, title, status, locked }) => (
  <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-subtle bg-card p-3 sm:px-4">
    <div className="flex items-center gap-3">
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent-light text-accent">
        <Icon size={16} />
      </span>
      <span className="font-semibold">{title}</span>
    </div>
    {locked ? (
      <Badge variant="neutral">
        <Lock className="mr-1 inline h-3 w-3" /> Locked
      </Badge>
    ) : status === "completed" ? (
      <Badge variant="success">
        <CheckCircle2 className="mr-1 inline h-3 w-3" /> Done
      </Badge>
    ) : status === "active" ? (
      <Badge variant="aurora">In progress</Badge>
    ) : (
      <Badge variant="neutral">Pending</Badge>
    )}
  </div>
);

// Cloudinary lesson streaming URLs for standard course chapters
const LESSON_VIDEO_FALLBACKS = {
  1: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625267/yanashri_lessons/ks8cstdrqzvjkhztbqmi.mp4",
  2: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625424/yanashri_lessons/xjqj24fyaqjxcuhbtgcf.mov",
  3: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625471/yanashri_lessons/ub03zze3rcnbgmouuwcp.mov",
  4: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625536/yanashri_lessons/wssk1tmf3bpj33ic4rfz.mov",
  5: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625577/yanashri_lessons/msfha0ixpdufh14zb3lg.mov",
  6: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625582/yanashri_lessons/s1iqiolgkib36alfpv0b.mov",
  7: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625587/yanashri_lessons/dkcrjpppdf9uob2buawf.mov",
  8: "https://res.cloudinary.com/zbwbepal/video/upload/v1791624772/yanashri_lessons/sjrdj49nmag1okmx976m.mov",
  9: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625614/yanashri_lessons/usknzsrzsn1dda20d1im.mov",
};

const ChapterPage = () => {
  const { chapterId } = useParams();
  const navigate = useNavigate();
  const videoRef = useRef(null);
  const subVideoRef = useRef(null);
  const { notify } = useToast();
  const calibration = useCalibration();
  const recorder = useAudioRecorder();
  const { refresh: refreshProgress } = useProgress();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [allChapters, setAllChapters] = useState([]);

  // Video state
  const [videoCompleted, setVideoCompleted] = useState(false);
  const [videoProgress, setVideoProgress] = useState(0);
  const [activeSubIndex, setActiveSubIndex] = useState(null);
  const [videoError, setVideoError] = useState(false);
  const [retryAsMp4, setRetryAsMp4] = useState(false);

  // Quiz state
  const [answers, setAnswers] = useState({});
  const [quizResult, setQuizResult] = useState(null);
  const [quizSubmitting, setQuizSubmitting] = useState(false);

  // Practice state
  const [practiceIndex, setPracticeIndex] = useState(0);
  const [practiceActive, setPracticeActive] = useState(false);
  const [practiceSessionId, setPracticeSessionId] = useState(null);
  const [practiceResults, setPracticeResults] = useState([]);
  const [practiceRunning, setPracticeRunning] = useState(false);
  const [practiceTarget, setPracticeTarget] = useState("");
  const [practiceFeedback, setPracticeFeedback] = useState("");
  const [practiceGuidance, setPracticeGuidance] = useState("");
  const [practiceDetected, setPracticeDetected] = useState("");

  const chapter = data?.chapter;
  const state = data?.state || {};
  const practice = chapter?.practice || {};
  const swaras = practice.swaras || [];
  const passThreshold = data?.pass_threshold ?? 70;

  const rawVideoUrl = data?.video_url || chapter?.video_external_url || chapter?.video_url;
  const fallbackUrl = LESSON_VIDEO_FALLBACKS[Number(chapterId)];
  // Prefer direct cloud streaming URL whenever available over local fallback sample videos
  const videoUrl =
    rawVideoUrl && (rawVideoUrl.startsWith("http://") || rawVideoUrl.startsWith("https://"))
      ? rawVideoUrl
      : fallbackUrl || rawVideoUrl;

  const subVideos = chapter?.sub_videos || [];
  const fullVideoSrc = videoUrl
    ? (videoUrl.startsWith("http://") || videoUrl.startsWith("https://")
        ? videoUrl
        : `${API_BASE}${videoUrl}`)
    : null;

  // Some mobile players cannot decode the original QuickTime lesson.
  const mp4Src = fullVideoSrc?.startsWith("https://res.cloudinary.com/") && /\.mov$/i.test(fullVideoSrc)
    ? fullVideoSrc.replace(/\.mov$/i, ".mp4")
    : null;
  const playbackSrc = retryAsMp4 && mp4Src ? mp4Src : fullVideoSrc;

  const getYouTubeEmbedUrl = (url) => {
    if (!url) return null;
    const match = url.match(/(?:youtu\.be\/|youtube\.com\/(?:embed\/|v\/|watch\?v=|watch\?.+&v=))([\w-]{11})/);
    return match ? `https://www.youtube-nocookie.com/embed/${match[1]}?rel=0&modestbranding=1` : null;
  };
  const youTubeEmbedUrl = getYouTubeEmbedUrl(fullVideoSrc);

  const subVideoSrc = (entry) =>
    `${API_BASE}/uploads/zip-video-entry?entry=${encodeURIComponent(entry)}`;

  const loadChapter = async () => {
    setLoading(true);
    try {
      const result = await getCourse(chapterId);
      setData(result);
      setVideoCompleted(!!result.state?.video_completed);
      if (result.state?.video_completed) setVideoProgress(100);
      const saved = result.state?.quiz_result;
      if (saved) {
        setQuizResult(saved);
        setAnswers(Object.fromEntries(
          saved.per_question.map(({ id, response }) => [id, response])
        ));
      }
    } catch (err) {
      notify("Failed to load chapter");
    } finally {
      setLoading(false);
    }
  };

  const loadAllChapters = async () => {
    try {
      const all = await getCourses();
      setAllChapters(all.chapters || []);
    } catch (err) {
      // not critical
    }
  };

  useEffect(() => {
    setData(null);
    setQuizResult(null);
    setAnswers({});
    setVideoCompleted(false);
    setRetryAsMp4(false);
    setVideoError(false);
    setVideoProgress(0);
    setActiveSubIndex(null);
    loadChapter();
    loadAllChapters();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chapterId]);

  const totalChapters = allChapters.length;
  const currentChapterNumber = useMemo(
    () => allChapters.findIndex((c) => String(c.id) === String(chapterId)) + 1,
    [allChapters, chapterId]
  );

  // ---------------- Video handling ----------------

  const handleVideoTimeUpdate = (event) => {
    const v = event.currentTarget;
    if (!v.duration || videoCompleted) return;
    const pct = (v.currentTime / v.duration) * 100;
    setVideoProgress(pct);
  };

  const handleVideoEnded = async () => {
    if (videoCompleted) return;
    setVideoCompleted(true);
    try {
      await completeVideo(chapterId);
      notify("Lesson video marked complete");
      await refreshProgress();
      await loadChapter();
    } catch (err) {
      notify("Could not mark video complete");
    }
  };

  const markVideoDoneManually = async () => {
    if (videoCompleted) return;
    setVideoCompleted(true);
    try {
      await completeVideo(chapterId);
      notify("Lesson video marked complete");
      await refreshProgress();
      await loadChapter();
    } catch (err) {
      notify("Could not mark video complete");
    }
  };

  // ---------------- Quiz handling ----------------

  const setAnswer = (qid, value) => {
    setAnswers((prev) => ({ ...prev, [qid]: value }));
  };

  const handleSubmitQuiz = async () => {
    if (quizSubmitting || quizResult || state.quiz_passed) return;
    setQuizSubmitting(true);
    try {
      const result = await submitQuiz(chapterId, answers);
      setQuizResult(result);
      if (result.passed) {
        notify(`Quiz passed: ${result.score}%`);
      } else {
        notify(`Score: ${result.score}% — review and retry.`);
      }
      setData((prev) => ({
        ...prev,
        state: {
          ...prev.state,
          quiz_score: result.score,
          quiz_passed: result.passed,
          step_unlocked: { ...prev.state.step_unlocked, practice: result.passed },
        },
      }));
      await refreshProgress();
    } catch (err) {
      const message = err?.response?.data?.error || "Quiz submission failed";
      notify(message);
    } finally {
      setQuizSubmitting(false);
    }
  };

  const retakeQuiz = () => {
    setQuizResult(null);
    setAnswers({});
  };

  // ---------------- Practice handling ----------------

  const { playTone: playPracticeReference, stopTone } = useReferenceTone(calibration.saFreq);

  const beginPractice = () => {
    setPracticeResults([]);
    setPracticeIndex(0);
    setPracticeActive(false);
    setPracticeSessionId(null);
    setPracticeTarget("");
    setPracticeFeedback("");
    setPracticeGuidance("");
    setPracticeDetected("");
  };

  const startChapterPractice = async () => {
    beginPractice();
    setPracticeRunning(true);
    const initialTarget = swaras[0] || "Sa";
    setPracticeTarget(initialTarget);
    setPracticeFeedback("Awaiting input");
    setPracticeGuidance("Listen to the reference tone, then play on your violin.");
    try {
      const resp = await startSession(`course_chapter_${chapterId}`, swaras);
      if (resp?.session_id) {
        setPracticeSessionId(resp.session_id);
      }
      setPracticeActive(true);
      notify("Chapter practice started");
      playPracticeReference(initialTarget);
    } catch (err) {
      notify("Could not start chapter practice session");
    } finally {
      setPracticeRunning(false);
    }
  };

  const handlePracticeStep = async () => {
    if (practiceIndex >= swaras.length) return;
    setPracticeRunning(true);
    setPracticeFeedback("Analyzing violin pitch...");
    try {
      stopTone();
      videoRef.current?.pause();
      subVideoRef.current?.pause();
      const { blob: audioBlob } = await recorder.recordClip(2.0);
      const result = await practiceStep({
        audioBlob,
        retries: 0,
        duration: 2.0,
        sa: calibration.saFreq ?? undefined,
        session_id: practiceSessionId || undefined,
      });
      if (result?.session_id) {
        setPracticeSessionId(result.session_id);
      }
      const accepted = result.accepted ?? result.correct;
      const total = result.total || swaras.length;
      const nextIndex = typeof result.next_index === "number" ? result.next_index : practiceIndex;
      const nextTarget = result.next_target || swaras[nextIndex] || null;
      const finished = !!result.finished;

      setPracticeFeedback(result.feedback || "");
      setPracticeGuidance(result.guidance || "");
      setPracticeDetected(result.detected || "--");

      setPracticeResults((prev) => [
        ...prev,
        {
          target: result.target,
          detected: result.detected || result.feedback,
          correct: result.correct,
          pitch: result.pitch,
        },
      ]);

      if (accepted && !finished) {
        setPracticeIndex(nextIndex);
        if (nextTarget) {
          setPracticeTarget(nextTarget);
          playPracticeReference(nextTarget);
        }
      }

      if (finished) {
        setPracticeIndex(total);
        const correctCount = practiceResults.filter((r) => r.correct).length + (result.correct ? 1 : 0);
        const accuracy = Math.round((correctCount / total) * 100);
        setPracticeFeedback("Practice complete!");
        try {
          await completePractice(chapterId, accuracy);
          notify(`Practice complete: ${accuracy}% accuracy`);
          await refreshProgress();
          await loadChapter();
        } catch (err) {
          notify("Practice completed successfully");
        }
      }
    } catch (err) {
      notify(err.message?.startsWith("Microphone") ? err.message : "Practice step failed. Please check microphone.");
    } finally {
      setPracticeRunning(false);
    }
  };

  // ---------------- Render ----------------

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <p className="text-secondary">Loading chapter...</p>
      </div>
    );
  }

  if (!chapter) {
    return (
      <div className="space-y-4">
        <h2 className="font-display text-3xl font-semibold">Chapter not found</h2>
        <Link to="/courses">
          <Button variant="secondary">Back to courses</Button>
        </Link>
      </div>
    );
  }

  const quizUnlocked = !!state.step_unlocked?.quiz;
  const practiceUnlocked = !!state.step_unlocked?.practice;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-6"
    >
      <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
        <Link to="/courses" className="inline-flex items-center gap-1 hover:text-primary">
          <ArrowLeft size={14} /> Courses
        </Link>
        <ChevronRight size={14} />
        <span>Chapter {currentChapterNumber || chapter.id} of {totalChapters || "--"}</span>
      </div>

      <section className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-secondary">Chapter {chapter.id}</p>
          <h2 className="font-display text-3xl font-semibold">{chapter.title}</h2>
          <p className="max-w-2xl text-sm text-secondary">{chapter.summary}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={state.video_completed ? "success" : "neutral"}>🎥 Video</Badge>
          <Badge variant={state.quiz_passed ? "success" : state.quiz_score != null ? "warning" : "neutral"}>📝 Quiz {state.quiz_score != null ? `${state.quiz_score}%` : ""}</Badge>
          <Badge variant={state.practice_completed ? "success" : "neutral"}>🎻 Practice {state.practice_accuracy ? `${state.practice_accuracy}%` : ""}</Badge>
        </div>
      </section>

      {/* VIDEO */}
      <Card>
        <CardContent className="space-y-4">
          <StepHeader
            icon={VideoIcon}
            title="1. Learn — Watch the lesson"
            status={state.video_completed ? "completed" : "active"}
            locked={false}
          />
          {youTubeEmbedUrl ? (
            <div className="overflow-hidden rounded-2xl border border-subtle bg-black aspect-video w-full">
              <iframe
                src={youTubeEmbedUrl}
                title={chapter?.title || "Lesson Video"}
                className="h-full w-full"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
              />
            </div>
          ) : fullVideoSrc ? (
            <div className="overflow-hidden rounded-2xl border border-subtle bg-black relative">
              <video
                ref={videoRef}
                key={playbackSrc}
                controls
                playsInline
                preload="metadata"
                className="block aspect-video w-full object-contain"
                onTimeUpdate={handleVideoTimeUpdate}
                onEnded={handleVideoEnded}
                onError={() => {
                  if (mp4Src && !retryAsMp4) setRetryAsMp4(true);
                  else setVideoError(true);
                }}
                onLoadedData={() => setVideoError(false)}
                src={playbackSrc}
              />
              {videoError && (
                <div className="p-4 bg-card/95 border-t border-subtle text-xs text-secondary flex flex-col sm:flex-row items-center justify-between gap-3">
                  <p>
                    Video clip is buffering or syncing from the cloud. You can retry or click below to mark as watched.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setVideoError(false);
                      if (videoRef.current) {
                        videoRef.current.load();
                      }
                    }}
                    className="px-3 py-1.5 rounded-xl border border-subtle bg-hover text-primary font-medium hover:bg-card transition shrink-0"
                  >
                    ↻ Retry Loading
                  </button>
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-secondary">No video uploaded for this chapter yet.</p>
          )}
          {subVideos.length > 0 && (
            <div className="space-y-3 rounded-2xl border border-subtle bg-card p-4">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                Sub-clips ({subVideos.length})
              </p>
              <div className="flex flex-wrap gap-2">
                {subVideos.map((sv, idx) => (
                  <button
                    key={sv.entry}
                    type="button"
                    onClick={() => setActiveSubIndex(idx)}
                    className={`rounded-xl border px-3 py-1.5 text-xs transition ${
                      activeSubIndex === idx
                        ? "border-subtle bg-accent-light text-accent"
                        : "border-subtle bg-card hover:border-hover"
                    }`}
                  >
                    ▶ {sv.title || `Clip ${idx + 1}`}
                  </button>
                ))}
              </div>
              {activeSubIndex !== null && subVideos[activeSubIndex] && (
                <div className="overflow-hidden rounded-2xl border border-subtle bg-black">
                  <video
                    ref={subVideoRef}
                    key={subVideos[activeSubIndex].entry}
                    controls
                    playsInline
                    preload="metadata"
                    className="block aspect-video w-full object-contain"
                    src={subVideoSrc(subVideos[activeSubIndex].entry)}
                  />
                </div>
              )}
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
            <div className="h-1 w-full sm:w-64 overflow-hidden rounded-full bg-hover">
              <div
                className="h-full bg-accent transition-all"
                style={{ width: `${videoProgress}%` }}
              />
            </div>
            <span>{Math.round(videoProgress)}% watched</span>
            <Button size="sm" variant="ghost" onClick={markVideoDoneManually} disabled={videoCompleted}>
              {videoCompleted ? "Video marked complete" : "I've watched it"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* QUIZ */}
      <Card>
        <CardContent className="space-y-4">
          <StepHeader
            icon={Sparkles}
            title="2. Quiz — Test your understanding"
            status={state.quiz_passed ? "completed" : quizUnlocked ? "active" : "locked"}
            locked={!quizUnlocked}
          />
          {!quizUnlocked && (
            <p className="rounded-2xl border border-subtle bg-accent-light px-4 py-3 text-sm text-secondary">
              Watch the video first to unlock the quiz.
            </p>
          )}
          {quizUnlocked && chapter.quiz && (
            <div className="space-y-6">
              {quizResult && !quizResult.per_question?.some((mark) => "response" in mark) && (
                <p className="text-sm text-secondary">
                  Your score is saved. Answer selections are unavailable for this earlier attempt.
                </p>
              )}
              {chapter.quiz.map((q, index) => (
                <div key={q.id} className="space-y-3 rounded-2xl border border-subtle bg-card p-4">
                  <p className="text-sm font-semibold text-primary">
                    Q{index + 1}. {q.question}
                  </p>

                  {q.type === "mcq" || q.type === "raga" ? (
                    <div className="grid gap-2 sm:grid-cols-2">
                      {(q.options || []).map((opt) => (
                        <button
                          key={opt}
                          type="button"
                          aria-pressed={answers[q.id] === opt}
                          onClick={() => setAnswer(q.id, opt)}
                          disabled={quizSubmitting || !!quizResult || state.quiz_passed}
                          className={`rounded-xl border px-3 py-2 text-left text-sm transition ${
                            answers[q.id] === opt
                              ? "border-current bg-accent-light text-accent font-semibold"
                              : "border-subtle bg-card hover:border-hover"
                          }`}
                        >
                          {opt}
                        </button>
                      ))}
                    </div>
                  ) : null}

                  {q.type === "truefalse" ? (
                    <div className="flex flex-wrap gap-2">
                      {[true, false].map((value) => (
                        <button
                          key={String(value)}
                          type="button"
                          aria-pressed={answers[q.id] === value}
                          onClick={() => setAnswer(q.id, value)}
                          disabled={quizSubmitting || !!quizResult || state.quiz_passed}
                          className={`rounded-xl border px-4 py-2 text-sm transition ${
                            answers[q.id] === value
                              ? "border-current bg-accent-light text-accent font-semibold"
                              : "border-subtle bg-card hover:border-hover"
                          }`}
                        >
                          {value ? "True" : "False"}
                        </button>
                      ))}
                    </div>
                  ) : null}

                  {q.type === "match_swara" ? (
                    <div className="grid gap-2 sm:grid-cols-2">
                      {(q.pairs || []).map(([swara]) => (
                        <div key={swara} className="flex items-center gap-2">
                          <span className="w-12 text-sm font-semibold">{swara}</span>
                          <input
                            type="text"
                            placeholder="Type the name"
                            value={answers[q.id]?.[swara] ?? ""}
                            onChange={(event) =>
                              setAnswer(q.id, {
                                ...(answers[q.id] || {}),
                                [swara]: event.target.value,
                              })
                            }
                            disabled={quizSubmitting || !!quizResult || state.quiz_passed}
                            className="flex-1 rounded-lg border border-subtle bg-card px-3 py-2 text-sm"
                          />
                        </div>
                      ))}
                    </div>
                  ) : null}

                  {quizResult?.per_question?.[index] && (
                    <p
                      className={`text-xs ${
                        quizResult.per_question?.[index]?.correct
                          ? "text-success"
                          : "text-error"
                      }`}
                    >
                      {quizResult.per_question?.[index]?.correct
                        ? "✓ Correct"
                        : "✗ Incorrect"}
                    </p>
                  )}
                </div>
              ))}

              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs text-muted">
                  Need {passThreshold}% to unlock practice.
                </p>
                <div className="flex flex-wrap gap-2">
                  {quizResult && !quizResult.passed && (
                    <Button variant="secondary" onClick={retakeQuiz}>
                      Retry quiz
                    </Button>
                  )}
                  {(!quizResult || state.quiz_passed) && (
                    <Button onClick={handleSubmitQuiz} disabled={quizSubmitting || state.quiz_passed}>
                      {state.quiz_passed ? "Quiz passed" : quizSubmitting ? "Scoring..." : "Submit answers"}
                    </Button>
                  )}
                </div>
              </div>

              {quizResult && (
                <div
                  role="status"
                  className="rounded-2xl border border-subtle bg-hover px-4 py-3 text-sm text-primary"
                >
                  Score: <span className="font-semibold">{quizResult.score}%</span>{" "}
                  ({quizResult.correct} of {quizResult.total_questions} correct).{" "}
                  {quizResult.passed
                    ? "Practice unlocked!"
                    : "Please review the lesson and retry the quiz."}
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* PRACTICE */}
      <Card>
        <CardContent className="space-y-4">
          <StepHeader
            icon={Music}
            title="3. Practice — Play it on your instrument"
            status={state.practice_completed ? "completed" : practiceUnlocked ? "active" : "locked"}
            locked={!practiceUnlocked}
          />
          {!practiceUnlocked && (
            <p className="rounded-2xl border border-subtle bg-accent-light px-4 py-3 text-sm text-secondary">
              Pass the quiz to unlock the practice session.
            </p>
          )}
          {practiceUnlocked && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="flex flex-wrap items-center gap-1.5 text-sm text-secondary">
                  Target swaras:{" "}
                  {swaras.map((sw, idx) => (
                    <span
                      key={`${sw}-${idx}`}
                      className={`rounded-lg px-2 py-1 text-xs font-semibold ${
                        practiceActive && practiceIndex === idx
                          ? "bg-accent text-white"
                          : "bg-hover text-secondary"
                      }`}
                    >
                      {sw}
                    </span>
                  ))}
                </p>
                <p className="text-xs text-muted">
                  Goal: at least {practice.target_accuracy || passThreshold}% correct.
                </p>
              </div>

              {practiceActive && (
                <div className="rounded-2xl border border-subtle bg-card p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-xs text-muted">Current Target Note</p>
                      <p className="text-3xl font-bold text-accent">
                        {practiceTarget || swaras[practiceIndex] || "Sa"}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-xs text-muted">Detected Note</p>
                      <p className="text-xl font-semibold text-primary">
                        {practiceDetected || "--"}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={practiceRunning}
                      onClick={() => playPracticeReference(practiceTarget || swaras[practiceIndex])}
                    >
                      <Play size={13} className="mr-1" /> Play Reference Tone
                    </Button>
                    {practiceFeedback && (
                      <Badge variant={practiceFeedback === "Correct" ? "success" : "neutral"}>
                        {practiceFeedback}
                      </Badge>
                    )}
                  </div>

                  {practiceGuidance && (
                    <p className="text-xs text-secondary rounded-xl bg-hover p-2.5 leading-relaxed">
                      {practiceGuidance}
                    </p>
                  )}
                </div>
              )}

              <div className="grid gap-2 sm:flex sm:flex-wrap sm:items-center">
                <Button onClick={startChapterPractice} disabled={practiceRunning || state.practice_completed}>
                  {state.practice_completed ? "Practice again" : practiceActive ? "Restart practice" : "Start practice"}
                </Button>
                <Button
                  variant="secondary"
                  onClick={handlePracticeStep}
                  disabled={!practiceActive || practiceRunning || practiceIndex >= swaras.length}
                >
                  {practiceRunning ? "Listening..." : `Check swara ${Math.min(practiceIndex + 1, swaras.length)}/${swaras.length}`}
                </Button>
                {practiceResults.length > 0 && (
                  <span className="text-xs text-muted">
                    {practiceResults.filter((r) => r.correct).length}/{practiceResults.length} correct
                  </span>
                )}
              </div>
              {state.practice_completed && (
                <div className="rounded-2xl border border-subtle bg-accent-light px-4 py-3 text-sm text-accent">
                  ✓ Practice completed with {state.practice_accuracy}% accuracy. Chapter done!
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {state.practice_completed && currentChapterNumber < totalChapters && (
        <div className="flex justify-end">
          <Button
            onClick={() => navigate(`/courses/${chapter.id + 1}`)}
          >
            <Award className="mr-2 h-4 w-4" /> Go to next chapter
          </Button>
        </div>
      )}

      {state.practice_completed && currentChapterNumber >= totalChapters && (
        <div className="rounded-2xl border bg-accent-light border-subtle px-4 py-3 text-sm text-accent">
          🎉 You've completed the entire course. Check the Dashboard for your badges!
        </div>
      )}
    </motion.div>
  );
};

export default ChapterPage;
