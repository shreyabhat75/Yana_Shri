import { test } from "node:test";
import assert from "node:assert/strict";
import { formatChatAnswer } from "../src/lib/chatMarkdown.js";

test("a flattened API reply becomes headings, numbered steps and bullets", () => {
  const reply = "Direct Answer A raga gives a melody its identity. " +
    "--- ### Raga Classification 1. Janaka: Parent scales. 2. Janya: Derived ragas. " +
    "--- ### Common Ragas (Examples) Here are two examples: \\* Mohanam \\* Malahari " +
    "--- ### Sources \\* Textbook Context: Carnatic Music, p. 49.";
  const result = formatChatAnswer(reply);
  assert.ok(result.startsWith("A raga"));
  assert.ok(result.includes("\n\n### Raga Classification\n1. **Janaka:** Parent scales.\n2. **Janya:**"));
  assert.ok(result.includes("\n\n### Common Ragas (Examples)\n\nHere are two examples:\n- Mohanam\n- Malahari"));
  assert.ok(result.endsWith("\n\n### Sources\n- **Textbook Context:** Carnatic Music, p. 49."));
  assert.equal(formatChatAnswer(result), result);
});

test("swara sequences get a separate line under the raga name and number", () => {
  const line = "### Examples * Kalyani (Sa, Ri2, Ga3, Ma2, Pa, Dha2, Ni3) - 65th Melakarta";
  assert.equal(formatChatAnswer(line), "### Examples\n- **Kalyani** · 65th Melakarta  \n  `Sa Ri2 Ga3 Ma2 Pa Dha2 Ni3`");
});

test("ordinary Markdown, calculations and inline notes survive cleanup", () => {
  for (const text of [
    "The total is 6 * 6 * 2 = 72. Listen to `Ri1` at 220.5 Hz on p. 49.",
    "Play `1. Sa 2. Ri` again.",
    "### Lesson\n\n1. Play Sa.\n   - Keep a steady bow.\n2. Pause.\n\n| a | b |\n|---|---|\n| 1 | 2 |",
    "A **raga** is a melodic framework.",
  ]) assert.equal(formatChatAnswer(text), text);
  const steps = formatChatAnswer("Use these steps: 1. Read p. 49. Repeat Ri1. 2. Play Sa.");
  assert.ok(steps.includes("Read p. 49. Repeat Ri1.\n2. Play Sa."));
});
