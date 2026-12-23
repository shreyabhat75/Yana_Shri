import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Send, Sparkles } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "../components/ui/button.jsx";
import { Card, CardContent } from "../components/ui/card.jsx";
import useChat from "../hooks/useChat";
import { getChatStatus } from "../services/api";

const SUGGESTIONS = [
  "What are the 12 swarasthanas in Carnatic music?",
  "Explain the difference between raga and tala",
  "How to practice Sarali Varisai on violin?",
  "What is the structure of a krithi?",
  "How to hold a violin bow correctly?",
  "Explain the 72 melakarta raga system",
];

const MarkdownContent = ({ content }) => (
  <div className="leading-relaxed text-sm space-y-2">
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        table: ({ children }) => <div className="overflow-x-auto"><table>{children}</table></div>,
        pre: ({ children }) => <pre className="overflow-x-auto">{children}</pre>,
        p: ({ children }) => <p className="mb-2 last:mb-0 leading-relaxed text-secondary">{children}</p>,
        ul: ({ children }) => <ul className="mb-2 list-disc pl-5 space-y-1 text-secondary">{children}</ul>,
        ol: ({ children }) => <ol className="mb-2 list-decimal pl-5 space-y-1 text-secondary">{children}</ol>,
        li: ({ children }) => <li className="leading-relaxed">{children}</li>,
        strong: ({ children }) => <strong className="font-semibold text-primary">{children}</strong>,
        code: ({ children }) => (
          <code className="rounded bg-accent-light px-1.5 py-0.5 text-xs font-mono font-semibold text-accent border border-accent/20">
            {children}
          </code>
        ),
        blockquote: ({ children }) => (
          <blockquote className="border-l-2 border-accent pl-3 py-1 my-2 bg-hover/50 italic text-muted text-xs rounded-r-lg">
            {children}
          </blockquote>
        ),
        h1: ({ children }) => <h1 className="mb-2 mt-3 text-base font-bold text-accent border-b border-subtle pb-1">{children}</h1>,
        h2: ({ children }) => <h2 className="mb-2 mt-3 text-sm font-bold text-primary">{children}</h2>,
        h3: ({ children }) => <h3 className="mb-1 mt-2 text-xs font-bold uppercase tracking-wider text-accent">{children}</h3>,
      }}
    >
      {content}
    </ReactMarkdown>
  </div>
);

const Chatbot = () => {
  const { messages, loading, sendMessage } = useChat();
  const [input, setInput] = useState("");
  const historyRef = useRef(null);
  const pageRef = useRef(null);
  const [status, setStatus] = useState("ready");
  const [showSuggestions, setShowSuggestions] = useState(true);

  const handleSend = () => {
    if (!input.trim() || loading) return;
    sendMessage(input);
    setInput("");
    setShowSuggestions(false);
  };

  const handleSuggestion = (text) => {
    sendMessage(text);
    setShowSuggestions(false);
  };

  useEffect(() => {
    const history = historyRef.current;
    if (messages.length > 1) history.scrollTop = history.scrollHeight;
  }, [messages, loading]);

  // Mobile keyboards can resize only the visual viewport (not the page).
  useEffect(() => {
    const viewport = window.visualViewport;
    if (!viewport) return;
    const resize = () => {
      if (viewport.scale !== 1) return;
      pageRef.current.style.setProperty("--visible-height", `${viewport.height}px`);
      pageRef.current.classList.toggle("short-chat", viewport.height < 550);
    };
    resize();
    viewport.addEventListener("resize", resize);
    return () => viewport.removeEventListener("resize", resize);
  }, []);

  useEffect(() => {
    let mounted = true;
    const checkStatus = async () => {
      try {
        const data = await getChatStatus();
        if (mounted) {
          setStatus(data.status || "ready");
        }
      } catch (error) {
        if (mounted) setStatus("ready");
      }
    };
    checkStatus();
    return () => { mounted = false; };
  }, []);

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      ref={pageRef}
      className="chat-page flex min-w-0 flex-col gap-3 sm:gap-5"
    >
      <section>
        <h2 className="font-display text-3xl font-semibold text-primary">Knowledge Assistant</h2>
        <p className="hidden text-secondary sm:block">
          Ask questions about Carnatic violin, raga theory, bowing, and swarasthana practice.
        </p>
      </section>

      <div className="chat-status hidden items-center gap-2 rounded-2xl border border-subtle bg-card px-4 py-2.5 text-xs text-secondary shadow-card sm:flex">
        <span className="h-2 w-2 rounded-full bg-success" />
        <span>Carnatic Knowledge Index: <strong>{status === "ready" ? "Active & Ready" : status}</strong></span>
      </div>

      <Card className="min-h-0 flex-1 lg:flex-none">
        <CardContent className="flex h-full flex-col p-3 lg:h-[65vh]">
          <div ref={historyRef} role="log" aria-label="Conversation" className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain pr-1">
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
                      className="w-full sm:w-auto rounded-2xl border border-subtle bg-card px-3 py-2 text-left text-sm text-secondary transition hover:border-hover hover:bg-accent-light hover:text-accent"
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
                  className={`min-w-0 max-w-[95%] sm:max-w-[80%] rounded-2xl px-3 sm:px-4 py-3 text-sm shadow-card ${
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
          </div>

          <form className="mt-3 flex shrink-0 gap-2" onSubmit={(event) => {
            event.preventDefault();
            handleSend();
          }}>
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              aria-label="Ask a question"
              enterKeyHint="send"
              placeholder="Ask about music…"
              className="flex-1 rounded-2xl border border-subtle bg-input px-4 py-3 text-sm text-primary placeholder:text-muted outline-none transition focus:border-accent"
            />
            <Button type="submit" aria-label="Send" className="px-3 sm:px-4" disabled={loading || !input.trim()}>
              <Send size={18} />
              <span className="hidden sm:inline">Send</span>
            </Button>
          </form>
        </CardContent>
      </Card>
    </motion.div>
  );
};

export default Chatbot;