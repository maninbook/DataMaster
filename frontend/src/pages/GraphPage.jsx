import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function GraphPage({ user }) {
  const [stats, setStats] = useState(null);
  const [query, setQuery] = useState("");
  const [facts, setFacts] = useState(null); // null=검색 전, []=결과 없음
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.graphStats().then(setStats).catch(() => {});
  }, []);

  const search = async (e) => {
    e?.preventDefault();
    const q = query.trim();
    if (!q || busy) return;
    setBusy(true);
    setError("");
    try {
      setFacts(await api.graphSearch(q));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="graph-page">
      <div className="page-head">
        <div>
          <h1>지식 그래프</h1>
          <p className="muted">
            문서에서 추출된 엔티티·관계를 탐색합니다. 내 직급 이하 열람등급 문서의 관계만 표시됩니다.
          </p>
        </div>
        {stats && stats.available && (
          <div className="graph-stats">
            <span>엔티티 <b>{stats.entities.toLocaleString()}</b></span>
            <span>관계 <b>{stats.relations.toLocaleString()}</b></span>
          </div>
        )}
      </div>

      {stats && !stats.available && (
        <div className="error-box">
          그래프 데이터베이스(Neo4j)에 연결할 수 없습니다. 서버 구성을 확인하세요.
        </div>
      )}

      <form className="graph-search" onSubmit={search}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="엔티티 이름으로 검색 (예: 에어컨, 서비스 센터, 리모컨…)"
        />
        <button className="btn primary" disabled={busy || !query.trim()}>
          {busy ? "검색 중…" : "검색"}
        </button>
      </form>
      {error && <div className="error-box">{error}</div>}

      {facts !== null && (
        <table className="table">
          <thead>
            <tr>
              <th>엔티티</th>
              <th>관계</th>
              <th>연결 엔티티</th>
              <th>출처</th>
            </tr>
          </thead>
          <tbody>
            {facts.length === 0 && (
              <tr>
                <td colSpan={4} className="empty-cell">
                  관련 관계를 찾지 못했습니다. 다른 키워드로 검색해 보세요.
                </td>
              </tr>
            )}
            {facts.map((f, i) => (
              <tr key={i}>
                <td className="entity-cell">{f.source}</td>
                <td>
                  <span className="relation-chip">{f.relation}</span>
                </td>
                <td className="entity-cell">{f.target}</td>
                <td className="muted small">
                  📄 {f.filename} p.{f.page}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {facts === null && (
        <div className="graph-empty muted">
          <p>🕸 검색어를 입력하면 해당 엔티티를 중심으로 연결된 관계를 보여줍니다.</p>
          <p className="small">
            문서 인덱싱 시 LLM이 엔티티(제품·부서·기능·부품 등)와 관계를 추출해 Neo4j에 저장하며,
            채팅 답변에도 이 관계 정보가 자동으로 활용됩니다(GraphRAG).
          </p>
        </div>
      )}
    </div>
  );
}
