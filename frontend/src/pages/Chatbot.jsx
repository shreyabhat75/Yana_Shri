import { memo, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowLeft, BookOpen, ChevronRight, ExternalLink, Loader2, Send, Sparkles, Zap } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "../components/ui/button.jsx";
import { Card } from "../components/ui/card.jsx";
import useChat from "../hooks/useChat";
import { questions } from "../lib/chatFaqs";
import "./Chatbot.css";

const topics = ["Popular", ...new Set(questions.map(item => item.topic))];

const QuestionList = ({ onSelect }) => {
  const [topic, setTopic] = useState("Popular");
  const items = questions.filter(item => topic === "Popular" ? item.featured : item.topic === topic);

  return (
    <section aria-label="Frequently asked questions" className="mx-auto w-full max-w-4xl">
      <h3 className="flex items-center gap-2 text-base font-semibold text-primary sm:text-lg">
        <Zap size={18} className="text-accent" aria-hidden /> Instant answers
      </h3>
      <div role="group" aria-label="Question topics" className="my-3 flex flex-wrap gap-1 sm:my-5 sm:gap-2">
        {topics.map(name => (
          <button
            key={name}
            type="button"
            aria-pressed={name === topic}
            onClick={() => setTopic(name)}
            className={`rounded-full px-3 py-2 text-sm font-medium transition-colors sm:px-4 ${
              name === topic ? "bg-accent text-white" : "bg-hover text-secondary hover:text-accent"
            }`}
          >
            {name}
          </button>
        ))}
      </div>
      <div className="grid gap-2 md:grid-cols-2 md:gap-3">
        {items.map(({ question }) => (
          <button
            key={question}
            type="button"
            onClick={() => onSelect(question)}
            className="flex items-center justify-between gap-2 rounded-2xl border border-subtle px-3 py-3 text-left text-sm font-medium leading-relaxed text-primary transition-colors hover:bg-accent-light hover:text-accent sm:px-5 sm:py-5 sm:text-base"
          >
            {question}
            <ChevronRight size={17} className="text-accent" aria-hidden />
          </button>
        ))}
      </div>
    </section>
  );
};

const markdownComponents = {
  table: ({ children }) => (
    <div className="overflow-x-auto rounded-xl border border-subtle">
      <table>{children}</table>
    </div>
  ),
  a: ({ href, children }) => <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>,
  img: ({ alt }) => alt || null,
};

const Message = memo(function Message({ message }) {
  if (message.role === "user") {
    return (
      <p className="ml-auto w-fit max-w-[95%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-accent px-4 py-3 text-sm leading-relaxed text-white sm:max-w-[85%] sm:text-base">
        {message.content}
      </p>
    );
  }
  return (
    <article className="min-w-0">
      <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-accent">
        <Sparkles size={16} aria-hidden /> Yana Shri
        {message.kind === "book" && <span className="text-xs font-normal text-muted">Lesson excerpts</span>}
      </div>
      <div className="chat-answer text-primary">
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
          {message.content}
        </ReactMarkdown>
      </div>
      {message.sources?.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-muted">
          <BookOpen size={14} aria-label="Sources" />
          {message.sources.map((source, i) => (
            source.url?.startsWith("https://") ? (
              <a key={i} href={source.url} target="_blank" rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-accent underline underline-offset-2">
                {source.label} <ExternalLink size={12} aria-hidden />
              </a>
            ) : (
              <span key={i} className="rounded-lg bg-hover px-2 py-1">
                {source.label || `p. ${source.page}`}
              </span>
            )
          ))}
        </div>
      )}
    </article>
  );
});

const Chatbot = () => {
  const { messages, loading, sendMessage } = useChat();
  const [input, setInput] = useState("");
  const [browsing, setBrowsing] = useState(false);
  const pageRef = useRef(null);
  const historyRef = useRef(null);
  const questionRef = useRef(null);
  const showQuestions = browsing || !messages.length;

  const ask = (text) => {
    if (!text.trim() || loading) return;
    sendMessage(text);
    setBrowsing(false);
    setInput("");
  };

  // Keep the start of a long answer visible, without scrolling the whole page.
  useLayoutEffect(() => {
    const history = historyRef.current;
    if (questionRef.current) history.scrollTop = questionRef.current.offsetTop;
  }, [messages]);

  // Mobile keyboards can resize only the visual viewport.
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

  return (
    <div ref={pageRef} className="chat-page flex min-w-0 flex-col gap-3 sm:gap-5">
      <section>
        <h2 className="font-display text-3xl font-semibold text-primary">Knowledge Assistant</h2>
        <p className="hidden text-secondary sm:block">Explore Carnatic violin, ragas and practice techniques.</p>
      </section>
      <Card className="flex min-h-0 flex-1 flex-col overflow-hidden">
        {showQuestions && (
          <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-4 sm:p-6">
            <QuestionList onSelect={ask} />
          </div>
        )}
        <div ref={historyRef} role="log" aria-label="Conversation" hidden={showQuestions}
          className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pb-5 sm:px-6">
          {messages.map((message, index) => (
            <div key={index} className="mx-auto max-w-3xl pt-5 sm:pt-6"
              ref={index === messages.length - (loading ? 1 : 2) ? questionRef : null}>
              <Message message={message} />
            </div>
          ))}
          {loading && (
            <p className="mx-auto flex max-w-3xl items-center gap-2 pt-5 text-sm text-muted">
              <Loader2 size={16} className="motion-safe:animate-spin" aria-hidden /> Finding an answer…
            </p>
          )}
        </div>
        <form className="flex shrink-0 items-stretch gap-2 border-t border-subtle p-3 sm:p-4"
          onSubmit={event => { event.preventDefault(); ask(input); }}>
          {messages.length > 0 && (
            <Button type="button" variant="secondary" className="px-2 sm:px-4" disabled={loading}
              onClick={() => setBrowsing(!browsing)} aria-label={browsing ? "Back to chat" : "Questions"}>
              {browsing ? <ArrowLeft size={18} /> : <BookOpen size={18} />}
              <span className="hidden sm:inline">{browsing ? "Back to chat" : "Questions"}</span>
            </Button>
          )}
          <input
            value={input}
            onChange={event => setInput(event.target.value)}
            aria-label="Ask a question"
            enterKeyHint="send"
            maxLength={2000}
            placeholder="Ask about music…"
            className="min-w-0 flex-1 rounded-2xl border border-subtle bg-input px-3 py-3 text-sm text-primary placeholder:text-muted outline-none focus:border-accent sm:px-4"
          />
          <Button type="submit" aria-label="Send" className="px-3 sm:px-4" disabled={loading || !input.trim()}>
            <Send size={18} />
            <span className="hidden sm:inline">Send</span>
          </Button>
        </form>
      </Card>
    </div>
  );
};

export default Chatbot;
