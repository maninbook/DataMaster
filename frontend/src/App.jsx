import { useEffect, useState } from "react";
import { api, FALLBACK_RANKS, getToken, setToken } from "./api.js";
import AuthPage from "./pages/AuthPage.jsx";
import ChatPage from "./pages/ChatPage.jsx";
import DocumentsPage from "./pages/DocumentsPage.jsx";
import GraphPage from "./pages/GraphPage.jsx";
import GraphViewPage from "./pages/GraphViewPage.jsx";
import AdminPage from "./pages/AdminPage.jsx";
import { RankBadge } from "./components.jsx";

const TABS = [
  { key: "chat", label: "💬 질의응답" },
  { key: "docs", label: "📁 문서 관리" },
  { key: "graph", label: "🕸 지식 그래프" },
  { key: "graphview", label: "🌐 그래프 뷰" },
  { key: "admin", label: "👥 직원 관리", adminOnly: true },
];

export default function App() {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(true);
  const [tab, setTab] = useState("chat");
  const [ranks, setRanks] = useState(FALLBACK_RANKS);

  useEffect(() => {
    api.health().then((h) => h?.ranks && setRanks(h.ranks)).catch(() => {});
    if (!getToken()) {
      setBooting(false);
      return;
    }
    api
      .me()
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setBooting(false));
  }, []);

  const logout = () => {
    setToken(null);
    setUser(null);
    setTab("chat");
  };

  if (booting) return <div className="boot">DataMaster 로딩 중…</div>;
  if (!user) return <AuthPage onLogin={setUser} />;

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">◆</span> DataMaster
          <div className="brand-sub">사내 문서 지식 에이전트</div>
        </div>
        <nav>
          {TABS.filter((t) => !t.adminOnly || user.is_admin).map((t) => (
            <button
              key={t.key}
              className={`nav-item ${tab === t.key ? "active" : ""}`}
              onClick={() => setTab(t.key)}
            >
              {t.label}
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="user-card">
            <div className="user-name">
              {user.name} <RankBadge level={user.rank_level} ranks={ranks} />
            </div>
            <div className="user-email">{user.email}</div>
            {user.is_admin && <div className="admin-tag">관리자</div>}
          </div>
          <button className="btn ghost small" onClick={logout}>
            로그아웃
          </button>
        </div>
      </aside>
      <main className="content">
        {tab === "chat" && <ChatPage user={user} ranks={ranks} />}
        {tab === "docs" && <DocumentsPage user={user} ranks={ranks} />}
        {tab === "graph" && <GraphPage user={user} />}
        {tab === "graphview" && <GraphViewPage />}
        {tab === "admin" && user.is_admin && <AdminPage user={user} ranks={ranks} />}
      </main>
    </div>
  );
}
