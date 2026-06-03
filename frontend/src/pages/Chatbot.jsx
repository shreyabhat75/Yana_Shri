import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Send } from "lucide-react";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import useChat from "../hooks/useChat";
import { getChatStatus, rebuildChatIndex } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";

const Chatbot = () => {
  const { messages, loading, sendMessage } = useChat();
  const [input, setInput] = useState("");
  const bottomRef = useRef(null);
  const [status, setStatus] = useState("idle");
  const [statusLoading, setStatusLoading] = useState(false);
  const { notify } = useToast();

  const handleSend = () => {
    if (!input.trim()) {
      return;
    }
    sendMessage(input);
    setInput("");
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    let mounted = true;

    const poll = async () => {
      try {
        const data = await getChatStatus();
        if (mounted) {
          setStatus(data.status || "idle");
          if (data.status === "ready") {
            setStatusLoading(false);
          }
        }
      } catch (error) {
        if (mounted) {
          setStatus("error");
        }
      }
    };

    poll();
    const interval = setInterval(poll, 5000);
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, []);

  const handleRebuild = async () => {
    setStatusLoading(true);
    try {
      await rebuildChatIndex();
      setStatus("building");
      notify("Chatbot is building the index...");
    } catch (error) {
      setStatusLoading(false);
      notify("Failed to start chatbot indexing");
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-6"
    >
      <section>
        <h2 className="font-display text-3xl font-semibold">Knowledge Assistant</h2>
        <p className="text-white/60">
          Ask questions about Carnatic violin lessons and techniques.
        </p>
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-sm">
        <span className="text-white/70">
          Chatbot status: {status === "ready" ? "Ready" : status === "building" ? "Building index" : "Idle"}
        </span>
        <Button
          variant="secondary"
          size="sm"
          onClick={handleRebuild}
          disabled={statusLoading || status === "building"}
        >
          {statusLoading || status === "building" ? "Building..." : "Build Index"}
        </Button>
      </div>

      <Card>
        <CardContent className="flex h-[65vh] flex-col">
          <div className="flex-1 space-y-4 overflow-y-auto pr-2">
            {messages.map((message, index) => (
              <div
                key={`${message.role}-${index}`}
                className={`flex ${
                  message.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                <div
                  className={`max-w-[70%] rounded-2xl px-4 py-3 text-sm shadow-glass ${
                    message.role === "user"
                      ? "bg-aurora-500/20 text-aurora-100"
                      : "bg-white/5 text-white/80"
                  }`}
                >
                  <p className="leading-relaxed whitespace-pre-wrap">
                    {message.content}
                  </p>
                  {message.role === "assistant" &&
                  Array.isArray(message.sources) &&
                  message.sources.length > 0 ? (
                    <div className="mt-3 flex flex-wrap gap-2 border-t border-white/10 pt-2">
                      {message.sources.map((source, sourceIndex) => (
                        <span
                          key={`${message.role}-${index}-${sourceIndex}`}
                          className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] uppercase tracking-wide text-white/60"
                          title={source.label}
                        >
                          {source.label || `${source.book || "Book"} p. ${source.page}`}
                        </span>
                      ))}
                    </div>
                  ) : null}
                </div>
              </div>
            ))}
            {loading && (
              <div className="flex justify-start">
                <div className="rounded-2xl bg-white/5 px-4 py-3 text-sm text-white/70">
                  <span className="animate-pulse">Typing…</span>
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
          <div className="mt-4 flex gap-3">
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask about swaras, lessons, technique..."
              className="flex-1 rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-sm text-white"
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  handleSend();
                }
              }}
            />
            <Button onClick={handleSend} disabled={loading}>
              <Send size={16} />
              Send
            </Button>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
};

export default Chatbot;
