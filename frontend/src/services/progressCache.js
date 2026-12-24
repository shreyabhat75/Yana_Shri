// Persistent course-progress cache.
//
// Two layers of memory so a user's video/quiz/practice activity survives
// across sessions:
//   1. A stable guest identity (sent to the backend) so the SQLite-backed
//      progress table remembers anonymous users too, not just logged-in ones.
//   2. A localStorage snapshot of the last /courses response, used to restore
//      the UI instantly and as a fallback when the backend is unreachable.

const coursesKey = (username) => `yana_course_cache_v2:${username}`;
const GUEST_KEY = "yana_guest_id";

export const getGuestUsername = () => {
  try {
    let id = localStorage.getItem(GUEST_KEY);
    if (!id) {
      id =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `g${Date.now()}${Math.random().toString(16).slice(2)}`;
      localStorage.setItem(GUEST_KEY, id);
    }
    return `guest_${id}`;
  } catch (_err) {
    return "guest_local";
  }
};

export const readCoursesCache = (username) => {
  try {
    const raw = localStorage.getItem(coursesKey(username));
    return raw ? JSON.parse(raw) : null;
  } catch (_err) {
    return null;
  }
};

export const writeCoursesCache = (data, username) => {
  if (!data) return;
  try {
    localStorage.setItem(
      coursesKey(username),
      JSON.stringify({ ...data, cached_at: new Date().toISOString() })
    );
  } catch (_err) {
    // storage full / private mode — cache is best-effort
  }
};

const recomputeDerived = (chapters) => {
  let prevCompleted = true;
  const recomputed = chapters.map((chapter, index) => {
    const unlocked = index === 0 ? true : prevCompleted;
    const entry = {
      ...chapter,
      unlocked,
      step_unlocked: {
        video: true,
        quiz: !!chapter.video_completed,
        practice: !!chapter.video_completed && !!chapter.quiz_passed,
      },
    };
    prevCompleted = !!entry.completed;
    return entry;
  });
  const completed = recomputed.filter((chapter) => chapter.completed).length;
  const total = recomputed.length;
  const firstPending = recomputed.find((chapter) => !chapter.completed);
  return {
    chapters: recomputed,
    completed_chapters: completed,
    total_chapters: total,
    completion_percent: total ? Math.round((completed / total) * 1000) / 10 : 0,
    current_chapter_id: firstPending ? firstPending.id : 0,
  };
};

// Merge a server-returned chapter `state` (raw progress fields) into the
// cached decorated chapter view so the next page load shows the activity
// even before the backend responds.
export const patchCachedChapter = (chapterId, state, username) => {
  if (!state) return;
  try {
    const cache = readCoursesCache(username);
    if (!cache?.progress?.chapters?.length) return;
    const chapters = cache.progress.chapters.map((chapter) => {
      if (String(chapter.id) !== String(chapterId)) return chapter;
      const video = !!chapter.video_completed || !!state.video_completed_at;
      const quizPassed = !!chapter.quiz_passed || !!state.quiz_passed;
      const practice = !!chapter.practice_completed || !!state.practice_completed_at;
      return {
        ...chapter,
        video_completed: video,
        quiz_score: state.quiz_score ?? chapter.quiz_score,
        quiz_passed: quizPassed,
        practice_completed: practice,
        practice_accuracy: state.practice_accuracy ?? chapter.practice_accuracy,
        completed: video && quizPassed && practice,
      };
    });
    cache.progress = { ...cache.progress, ...recomputeDerived(chapters) };
    writeCoursesCache(cache, username);
  } catch (_err) {
    // ignore cache errors
  }
};

// Shape the cached snapshot as a /courses payload when the backend is down.
export const cachedCoursesResponse = (username) => {
  const cache = readCoursesCache(username);
  if (!cache) return null;
  return {
    course_name: cache.course_name,
    description: cache.description,
    pass_threshold: cache.pass_threshold,
    chapters: cache.chapters || [],
    progress: cache.progress || null,
    _from_cache: true,
    cached_at: cache.cached_at,
  };
};

export const cachedProgressResponse = (username) => {
  const cache = readCoursesCache(username);
  if (!cache?.progress) return null;
  return cache.progress;
};
