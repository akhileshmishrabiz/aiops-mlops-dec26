import { useEffect, useRef, useState } from "react";
import { askQuestion } from "../api.js";
import { MODE_LABELS } from "./ModelPicker.jsx";

export default function Chat({ settings }) {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const bottom = useRef(null);

  useEffect(() => bottom.current?.scrollIntoView({ behavior: "smooth" }), [messages]);

  // Update the last message (the assistant answer being streamed).
  const updateLast = (change) =>
    setMessages((msgs) => [...msgs.slice(0, -1), { ...msgs.at(-1), ...change(msgs.at(-1)) }]);

  async function send(e) {
    e.preventDefault();
    const q = question.trim();
    if (!q || loading) return;

    setQuestion("");
    setLoading(true);
    setMessages((msgs) => [
      ...msgs,
      { role: "user", text: q },
      { role: "assistant", text: "", sources: [], model: settings.model, mode: settings.mode },
    ]);

    try {
      await askQuestion(
        { question: q, provider: settings.provider, model: settings.model, top_k: settings.topK, mode: settings.mode },
        (event) => {
          if (event.type === "sources") updateLast(() => ({ sources: event.sources }));
          if (event.type === "token") updateLast((m) => ({ text: m.text + event.content }));
          if (event.type === "error") updateLast(() => ({ error: event.error }));
        }
      );
    } catch (err) {
      updateLast(() => ({ error: err.message }));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="chat">
      <div className="messages">
        {messages.length === 0 && (
          <div className="empty">
            Upload documents on the left, then ask a question about them.
            <br />
            Using <b>{settings.provider}</b> / <code>{settings.model || "…"}</code>
          </div>
        )}
        {messages.map((m, i) => (
          <Message key={i} message={m} thinking={loading && i === messages.length - 1} />
        ))}
        <div ref={bottom} />
      </div>

      <form className="ask" onSubmit={send}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask something about your documents…"
          autoFocus
        />
        <button disabled={loading || !question.trim()}>{loading ? "…" : "Ask"}</button>
      </form>
    </div>
  );
}

function Message({ message, thinking }) {
  if (message.role === "user") return <div className="msg user">{message.text}</div>;

  return (
    <div className="msg assistant">
      <div className="msg-model">{message.model} · {MODE_LABELS[message.mode]}</div>
      <div className="msg-text">{message.text || (thinking && !message.error ? "Thinking…" : "")}</div>
      {message.error && <div className="error small">{message.error}</div>}
      {message.sources?.length > 0 && (
        <details className="sources">
          <summary>{message.sources.length} sources</summary>
          {message.sources.map((s, i) => (
            <div key={i} className="source">
              <div className="source-head">
                [{i + 1}] {s.doc_name} <span>score {s.score}</span>
              </div>
              <p>{s.text}</p>
            </div>
          ))}
        </details>
      )}
    </div>
  );
}
