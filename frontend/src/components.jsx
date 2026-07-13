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
