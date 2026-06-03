import { useState } from "react";
import { askChatbot } from "../services/api";

const useChat = () => {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Ask me anything about Carnatic violin.",
      sources: [],
    },
  ]);
  const [loading, setLoading] = useState(false);

  const sendMessage = async (content) => {
    if (!content.trim()) {
      return;
    }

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
          content: "Backend offline.",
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
