import { useEffect, useRef, useState } from "react";
import { findFaq } from "../lib/chatFaqs";
import { askChatbot } from "../services/api";

const useChat = () => {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const pending = useRef(null);

  useEffect(() => () => pending.current?.abort(), []);

  const sendMessage = async (content) => {
    const question = content.trim();
    if (!question || pending.current) return;

    const user = { role: "user", content: question };
    const faq = findFaq(question);
    if (faq) {
      setMessages(prev => [...prev, user, {
        role: "assistant", content: faq.answer, sources: faq.sources, kind: "faq",
      }]);
      return;
    }

    const controller = new AbortController();
    pending.current = controller;
    setMessages(prev => [...prev, user]);
    setLoading(true);
    try {
      const data = await askChatbot(question, controller.signal);
      const answer = data.response || data.answer;
      if (!answer?.trim()) throw new Error("Empty reply");
      setMessages(prev => [...prev, {
        role: "assistant",
        content: answer,
        sources: Array.isArray(data.sources) ? data.sources : [],
        kind: data.kind,
      }]);
    } catch (error) {
      if (controller.signal.aborted) return;
      const reason = error.response?.status === 429
        ? "Please wait a minute before trying again."
        : "I couldn’t reach the tutor. Try again in a moment.";
      setMessages(prev => [...prev, {
        role: "assistant",
        content: reason + " You can still open **Questions** for instant answers.",
        kind: "error",
      }]);
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setLoading(false);
    }
  };

  return { messages, loading, sendMessage };
};

export default useChat;
