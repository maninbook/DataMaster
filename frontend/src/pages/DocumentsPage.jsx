import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { DocProgress, RankBadge, StatusBadge } from "../components.jsx";

export default function DocumentsPage({ user, ranks }) {
  const [docs, setDocs] = useState([]);
  const [file, setFile] = useState(null);
  const [minRank, setMinRank] = useState(1);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const fileRef = useRef(null);

  const refresh = useCallback(() => {
    api.listDocuments().then(setDocs).catch((e) => setError(e.message));
  }, []);

  useEffect(refresh, [refresh]);

  // 처리 중 문서가 있으면 2초 간격 폴링 (진행률 갱신)
  useEffect(() => {
    if (!docs.some((d) => d.status === "processing")) return;
    const timer = setInterval(refresh, 2000);
    return () => clearInterval(timer);
  }, [docs, refresh]);

  const upload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setError("");
    setBusy(true);
    try {
      await api.uploadDocument(file, minRank);
      setFile(null);
      if (fileRef.current) fileRef.current.value = "";
      refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async (doc) => {
    if (!confirm(`'${doc.filename}' 문서를 삭제할까요? 검색 인덱스에서도 제거됩니다.`)) return;
    try {
      await api.deleteDocument(doc.id);
      refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const reindex = async (doc) => {
    setError("");
    try {
      await api.reindexDocument(doc.id);
      refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const myRankOptions = Object.entries(ranks)
    .map(([lv, label]) => [Number(lv), label])
    .filter(([lv]) => lv <= user.rank_level);

  return (
    <div className="docs-page">
      <div className="page-head">
        <div>
          <h1>문서 관리</h1>
          <p className="muted">
            업로드된 문서는 VLM이 표·차트까지 파싱해 인덱싱합니다. 열람등급 이상 직급만 검색할 수 있습니다.
          </p>
        </div>
      </div>

      <form className="upload-card" onSubmit={upload}>
        <div className="upload-row">
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.pptx,.ppt,.docx,.doc,.xlsx,.xls"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          <label className="rank-select">
            열람등급 (이 직급 이상만 열람)
            <select value={minRank} onChange={(e) => setMinRank(Number(e.target.value))}>
              {myRankOptions.map(([lv, label]) => (
                <option key={lv} value={lv}>
                  {label} 이상
                </option>
              ))}
            </select>
          </label>
          <button className="btn primary" disabled={!file || busy}>
            {busy ? "업로드 중…" : "업로드"}
          </button>
        </div>
        <p className="muted small">
          지원 형식: PDF, PPT(X), DOC(X), XLS(X) · 본인 직급({ranks[user.rank_level]})보다 높은 등급은 설정할 수 없습니다.
        </p>
        {error && <div className="error-box">{error}</div>}
      </form>

      <table className="table">
        <thead>
          <tr>
            <th>파일명</th>
            <th>열람등급</th>
            <th>상태</th>
            <th>페이지</th>
            <th>청크</th>
            <th>업로드일</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {docs.length === 0 && (
            <tr>
              <td colSpan={7} className="empty-cell">
                표시할 문서가 없습니다. 첫 문서를 업로드해 보세요.
              </td>
            </tr>
          )}
          {docs.map((d) => (
            <tr key={d.id}>
              <td className="fname">📄 {d.filename}</td>
              <td>
                <RankBadge level={d.min_rank_level} ranks={ranks} /> 이상
              </td>
              <td>
                {d.status === "processing" ? (
                  <DocProgress doc={d} />
                ) : (
                  <StatusBadge status={d.status} />
                )}
                {d.status === "failed" && d.error && (
                  <div className="muted small" title={d.error}>
                    {d.error.slice(0, 60)}…
                  </div>
                )}
              </td>
              <td>{d.page_count ?? "–"}</td>
              <td>{d.chunk_count ?? "–"}</td>
              <td className="muted">{new Date(d.created_at).toLocaleString("ko-KR")}</td>
              <td>
                {(user.is_admin || d.owner_id === user.id) && (
                  <div className="row-actions">
                    {d.status === "failed" && (
                      <button className="btn small" onClick={() => reindex(d)}>
                        재시도
                      </button>
                    )}
                    <button className="btn danger small" onClick={() => remove(d)}>
                      삭제
                    </button>
                  </div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
