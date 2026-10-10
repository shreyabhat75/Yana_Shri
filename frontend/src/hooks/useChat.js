import { useState } from "react";
import { askChatbot } from "../services/api";

const useChat = () => {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Welcome to the Carnatic Music Knowledge Assistant! I can help you with raga theory, violin techniques, swara practice, and more. Pick a question below or type your own.",
      sources: [],
    },
  ]);
  const [loading, setLoading] = useState(false);

  const sendMessage = async (content) => {
    if (!content.trim()) return;

    const nextMessages = [...messages, { role: "user", content }];
    setMessages(nextMessages);
    setLoading(true);

    try {
      const data = await askChatbot(content);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.response || data.answer || "",
          sources: Array.isArray(data.sources) ? data.sources : [],
        },
      ]);
    } catch (error) {
      console.log("/chat error", error?.response?.data || error?.message);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Backend offline. Please make sure the server is running.",
          sources: [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return { messages, loading, sendMessage };
};

export default useChat;
