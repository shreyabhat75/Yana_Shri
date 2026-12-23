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
