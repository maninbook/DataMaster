import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { RankBadge } from "../components.jsx";

export default function ChatPage({ user, ranks }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [threadId, setThreadId] = useState(null);
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const send = async (e) => {
    e?.preventDefault();
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: text }]);
    setBusy(true);
    try {
      const res = await api.chat(text, threadId);
      setThreadId(res.thread_id);
      setMessages((m) => [
        ...m,
        { role: "assistant", content: res.answer, sources: res.sources, route: res.route },
      ]);
    } catch (err) {
      setMessages((m) => [...m, { role: "assistant", content: `오류: ${err.message}`, error: true }]);
    } finally {
      setBusy(false);
    }
  };

  const newThread = () => {
    setMessages([]);
    setThreadId(null);
  };

  return (
    <div className="chat-page">
      <div className="page-head">
        <div>
          <h1>질의응답</h1>
          <p className="muted">
            내 직급(<RankBadge level={user.rank_level} ranks={ranks} />) 이하 열람등급 문서에서만 검색됩니다.
          </p>
        </div>
        <button className="btn ghost" onClick={newThread} disabled={messages.length === 0}>
          + 새 대화
        </button>
      </div>

      <div className="chat-scroll">
        {messages.length === 0 && (
          <div className="chat-empty">
            <div className="chat-empty-icon">💬</div>
            <p>업로드된 사내 문서에 대해 질문해 보세요.</p>
            <p className="muted small">예: "3분기 실적 요약해줘", "구조조정 계획에서 감축 인원은?"</p>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`bubble-row ${m.role}`}>
            <div className={`bubble ${m.role} ${m.error ? "err" : ""}`}>
              <div className="bubble-text">{m.content}</div>
              {m.sources?.length > 0 && (
                <div className="sources">
                  {m.sources.map((s, j) => (
                    <span key={j} className="source-chip" title={s.document_id}>
                      📄 {s.filename} p.{s.page}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="bubble-row assistant">
            <div className="bubble assistant thinking">문서를 검색하고 있습니다…</div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form className="chat-input" onSubmit={send}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="문서 내용에 대해 질문하세요…"
          disabled={busy}
        />
        <button className="btn primary" disabled={busy || !input.trim()}>
          전송
        </button>
      </form>
    </div>
  );
}
