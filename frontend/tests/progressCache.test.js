import test from "node:test";
import assert from "node:assert/strict";
import {
  cachedProgressResponse,
  patchCachedChapter,
  writeCoursesCache,
} from "../src/services/progressCache.js";

test("MG09 restores only the current learner's progress on shared devices", () => {
  const storage = new Map();
  const original = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    value: {
      getItem: (key) => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
    },
  });
  try {
    const initial = { progress: { chapters: [{ id: 1 }, { id: 2 }] } };
    writeCoursesCache(initial, "first");
    assert.equal(cachedProgressResponse("second"), null);
    writeCoursesCache(initial, "second");
    patchCachedChapter(1, { video_completed_at: "now", quiz_score: 100, quiz_passed: true }, "first");
    const [one, two] = cachedProgressResponse("first").chapters;
    assert.equal(one.step_unlocked.practice, true);
    assert.equal(one.completed, false);
    assert.equal(two.unlocked, false);
    assert.deepEqual(cachedProgressResponse("second"), initial.progress);
  } finally {
    if (original) Object.defineProperty(globalThis, "localStorage", original);
    else delete globalThis.localStorage;
  }
});
