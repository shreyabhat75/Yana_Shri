import catalog from "../chatFaqs.json";

export const questions = catalog.faqs;

// Match complete questions. Keep extra words so follow-up questions reach the tutor.
const keyFor = (question) => question
  .toLowerCase()
  .replace(/what['’]s\b/g, "what is")
  .replace(/\bsa['’′]/g, "upper sa")
  .replace(/&/g, " and ")
  .replace(/[^\p{L}\p{N}]+/gu, " ")
  .trim()
  .replace(/^(?:please |can you |could you )+/, "")
  .replace(/^(?:what (?:is|are)|explain|tell me about|how (?:do i|can i|to)|define) /, "")
  .replace(/^(?:an?|the) /, "")
  .replace(/ please$/, "")
  .split(" ")
  .map(word => Object.hasOwn(catalog.spelling, word) ? catalog.spelling[word] : word)
  .join(" ");

const answers = new Map();
for (const item of questions) {
  for (const phrase of [item.question, ...item.aliases]) answers.set(keyFor(phrase), item);
}

export const findFaq = (question) => answers.get(keyFor(question));

const { scope } = catalog;
const musicWords = new Set(scope.topics.join(" ").split(" "));
export const scopeReply = scope.reply;

// Run before sending free-form questions to the server. Keep the same complete
// word matching in backend/chat_faqs.py for clients that call /chat directly.
const containsPhrase = (key, phrases) => phrases.some(p => (" " + key + " ").includes(" " + p + " "));
const hasTopic = key => scope.exact.includes(key) || key.split(" ").some(word => musicWords.has(word))
  || containsPhrase(key, scope.phrases);

// Detect independent requests without separating comparisons like "raga and tala".
const newRequest = /(?:[?!;.]\s*|,\s+|\s+(?:and|then|also|but)\s+)(?=(?:also |please )?(?:who|what|where|when|which|why|how|tell|explain|calculate|solve|give|write|show|list|name|define|can|could)\b)/i;

export function isMusicQuestion(question) {
  const key = keyFor(question);
  if (!hasTopic(key) || containsPhrase(key, scope.unrelated)) return false;
  return question.split(newRequest).every((part, index) =>
    hasTopic(keyFor(part)) || (index === 0
      ? /^(?:hi|hello|hey|namaste)$/i.test(part.trim())
      : /\b(?:it|these|those|them|its)\b/i.test(part))
  );
}
