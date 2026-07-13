const RANK_CLASS = { 1: "r1", 2: "r2", 3: "r3", 4: "r4", 5: "r5", 6: "r6" };

export function RankBadge({ level, ranks }) {
  return (
    <span className={`rank-badge ${RANK_CLASS[level] || "r1"}`}>
      {ranks?.[level] ?? level}
    </span>
  );
}

export function StatusBadge({ status }) {
  const map = {
    processing: ["처리 중", "st-processing"],
    ready: ["완료", "st-ready"],
    failed: ["실패", "st-failed"],
  };
  const [label, cls] = map[status] || [status, ""];
  return <span className={`status-badge ${cls}`}>{label}</span>;
}

export function DocProgress({ doc }) {
  // 변환 단계: page_count 미확정 → 인디터미네이트 바
  if (!doc.page_count) {
    return (
      <div className="progress-wrap">
        <div className="progress-track">
          <div className="progress-fill indeterminate" />
        </div>
        <span className="progress-label">문서 변환 중…</span>
      </div>
    );
  }
  // 파싱 단계: pages_done / page_count
  const pct = Math.round((doc.pages_done / doc.page_count) * 100);
  const embedding = doc.pages_done >= doc.page_count;
  return (
    <div className="progress-wrap">
      <div className="progress-track">
        <div
          className={`progress-fill ${embedding ? "indeterminate" : ""}`}
          style={embedding ? undefined : { width: `${pct}%` }}
        />
      </div>
      <span className="progress-label">
        {embedding
          ? "임베딩·인덱싱 중…"
          : `페이지 파싱 ${doc.pages_done}/${doc.page_count} (${pct}%)`}
      </span>
    </div>
  );
}
