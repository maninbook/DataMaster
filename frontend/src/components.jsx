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

const PHASE_LABELS = {
  convert: "문서 변환 중…",
  parse: "페이지 파싱",
  embed: "임베딩·인덱싱 중…",
  graph: "지식그래프 추출",
};

export function DocProgress({ doc }) {
  const phase = doc.phase || (!doc.page_count ? "convert" : "parse");
  const determinate = (phase === "parse" || phase === "graph") && doc.page_count;
  if (!determinate) {
    return (
      <div className="progress-wrap">
        <div className="progress-track">
          <div className="progress-fill indeterminate" />
        </div>
        <span className="progress-label">{PHASE_LABELS[phase] || "처리 중…"}</span>
      </div>
    );
  }
  const pct = Math.round((doc.pages_done / doc.page_count) * 100);
  return (
    <div className="progress-wrap">
      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="progress-label">
        {PHASE_LABELS[phase]} {doc.pages_done}/{doc.page_count} ({pct}%)
      </span>
    </div>
  );
}
