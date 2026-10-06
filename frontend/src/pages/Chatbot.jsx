import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Send, Sparkles, RefreshCw } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import useChat from "../hooks/useChat";
import { getChatStatus, rebuildChatIndex } from "../services/api";
import { useToast } from "../components/ToastProvider.jsx";

const SUGGESTIONS = [
  "What are the 12 swarasthanas in Carnatic music?",
  "Explain the difference between raga and tala",
  "How to practice Sarali Varisai on violin?",
  "What is the structure of a krithi?",
  "How to hold a violin bow correctly?",
  "Explain the 72 melakarta raga system",
];

const MarkdownContent = ({ content }) => (
  <div className="leading-relaxed text-sm">
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        p: ({ children }) => <p className="mb-2 last:mb-0 leading-relaxed">{children}</p>,
        ul: ({ children }) => <ul className="mb-2 list-disc pl-5 space-y-1">{children}</ul>,
        ol: ({ children }) => <ol className="mb-2 list-decimal pl-5 space-y-1">{children}</ol>,
        li: ({ children }) => <li className="leading-relaxed">{children}</li>,
        strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
        code: ({ children }) => (
          <code className="rounded bg-hover px-1.5 py-0.5 text-xs font-mono">{children}</code>
        ),
        h1: ({ children }) => <h1 className="mb-2 text-base font-semibold">{children}</h1>,
        h2: ({ children }) => <h2 className="mb-2 text-sm font-semibold">{children}</h2>,
        h3: ({ children }) => <h3 className="mb-1 text-sm font-semibold">{children}</h3>,
      }}
    >
      {content}
    </ReactMarkdown>
  </div>
);

const Chatbot = () => {
  const { messages, loading, sendMessage } = useChat();
  const [input, setInput] = useState("");
  const bottomRef = useRef(null);
  const [status, setStatus] = useState("idle");
  const [statusLoading, setStatusLoading] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(true);
  const { notify } = useToast();

  const handleSend = () => {
    if (!input.trim()) return;
    sendMessage(input);
    setInput("");
    setShowSuggestions(false);
  };

  const handleSuggestion = (text) => {
    sendMessage(text);
    setShowSuggestions(false);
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
          if (data.status === "ready") setStatusLoading(false);
        }
      } catch (error) {
        if (mounted) setStatus("error");
      }
    };
    poll();
    const interval = setInterval(poll, 5000);
    return () => { mounted = false; clearInterval(interval); };
  }, []);

  const handleRebuild = async () => {
    setStatusLoading(true);
    try {
      await rebuildChatIndex();
      setStatus("building");
      notify("Rebuilding knowledge index...");
    } catch (error) {
      setStatusLoading(false);
      notify("Failed to start indexing");
    }
  };

  const statusColor = status === "ready" ? "bg-success" : status === "building" ? "bg-warning" : "bg-error";
  const statusLabel = status === "ready" ? "Ready" : status === "building" ? "Building index" : "Idle";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="space-y-6"
    >
      <section>
        <h2 className="font-display text-3xl font-semibold text-primary">Knowledge Assistant</h2>
        <p className="text-secondary">
          Ask questions about Carnatic violin, raga theory, and techniques.
        </p>
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-subtle bg-card px-4 py-3 text-sm shadow-card">
        <div className="flex items-center gap-2">
          <span className={`h-2 w-2 rounded-full ${statusColor}`} />
          <span className="text-secondary">Index: {statusLabel}</span>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={handleRebuild}
          disabled={statusLoading || status === "building"}
        >
          <RefreshCw size={14} className={`mr-1 ${status === "building" ? "animate-spin" : ""}`} />
          {statusLoading || status === "building" ? "Building..." : "Rebuild"}
        </Button>
      </div>

      <Card>
        <CardContent className="flex h-[65vh] flex-col">
          <div className="flex-1 space-y-4 overflow-y-auto pr-2">
            {showSuggestions && messages.length === 1 && (
              <div className="mb-4">
                <p className="mb-3 flex items-center gap-2 text-sm text-muted">
                  <Sparkles size={14} /> Try asking:
                </p>
                <div className="flex flex-wrap gap-2">
                  {SUGGESTIONS.map((s, i) => (
                    <button
                      key={i}
                      onClick={() => handleSuggestion(s)}
                      className="rounded-full border border-subtle bg-card px-3 py-1.5 text-xs text-secondary transition hover:border-hover hover:bg-accent-light hover:text-accent"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((message, index) => (
              <div
                key={index}
                className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm shadow-card ${
                    message.role === "user"
                      ? "bg-accent text-white"
                      : "bg-card text-primary border border-subtle"
                  }`}
                >
                  {message.role === "user" ? (
                    <p className="leading-relaxed whitespace-pre-wrap">{message.content}</p>
                  ) : (
                    <MarkdownContent content={message.content} />
                  )}
                  {message.role === "assistant" && message.sources?.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2 border-t border-subtle pt-2">
                      {message.sources.map((source, si) => (
                        <span
                          key={si}
                          className="rounded-full bg-hover px-2 py-0.5 text-[10px] uppercase tracking-wide text-muted"
                          title={source.label}
                        >
                          {source.label || `p. ${source.page}`}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {loading && (
              <div className="flex justify-start">
                <div className="rounded-2xl bg-card border border-subtle px-4 py-3 text-sm text-muted shadow-card">
                  <span className="inline-flex gap-1">
                    <span className="animate-bounce">.</span>
                    <span className="animate-bounce" style={{ animationDelay: "0.15s" }}>.</span>
                    <span className="animate-bounce" style={{ animationDelay: "0.3s" }}>.</span>
                  </span>
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <div className="mt-4 flex gap-3">
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask about swaras, ragas, techniques..."
              className="flex-1 rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary placeholder:text-muted outline-none transition focus:border-accent"
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  handleSend();
                }
              }}
            />
            <Button onClick={handleSend} disabled={loading}>
              <Send size={16} className="mr-1" />
              Send
            </Button>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
};

export default Chatbot;