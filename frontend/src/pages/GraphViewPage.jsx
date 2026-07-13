import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { api } from "../api.js";

// 엔티티 유형별 색상 (기업용 팔레트)
const TYPE_COLORS = {
  제품: "#1e3a5f",
  부서: "#22705d",
  인물: "#96660f",
  기능: "#4d4499",
  부품: "#38618c",
  서비스: "#8f4d3a",
};
const FALLBACK_COLORS = ["#5d6b7e", "#7a5c8a", "#4a7a6a", "#8a6a4a"];

function colorForType(type) {
  if (TYPE_COLORS[type]) return TYPE_COLORS[type];
  let hash = 0;
  for (const ch of type || "") hash = (hash * 31 + ch.charCodeAt(0)) | 0;
  return FALLBACK_COLORS[Math.abs(hash) % FALLBACK_COLORS.length];
}

export default function GraphViewPage() {
  const [data, setData] = useState({ nodes: [], links: [] });
  const [query, setQuery] = useState("");
  const [focus, setFocus] = useState(""); // 현재 적용된 중심 엔티티
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const wrapRef = useRef(null);
  const graphRef = useRef(null);
  const [size, setSize] = useState({ width: 800, height: 560 });

  // 컨테이너 크기 추적
  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const update = () =>
      setSize({ width: el.clientWidth, height: Math.max(el.clientHeight, 420) });
    update();
    const observer = new ResizeObserver(update);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const didFit = useRef(false);

  const load = useCallback(async (q = "") => {
    setBusy(true);
    setError("");
    try {
      const network = await api.graphNetwork(q);
      didFit.current = false;
      setData(network);
      setFocus(q);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, []);

  // force 레이아웃이 안정화되면 화면에 맞춰 줌 (데이터 로드당 1회)
  const onEngineStop = useCallback(() => {
    if (!didFit.current) {
      didFit.current = true;
      graphRef.current?.zoomToFit(600, 50);
    }
  }, []);

  useEffect(() => {
    load("");
  }, [load]);

  const search = (e) => {
    e?.preventDefault();
    load(query.trim());
  };

  const onNodeClick = useCallback(
    (node) => {
      setQuery(node.id);
      load(node.id);
    },
    [load]
  );

  const typeLegend = useMemo(() => {
    const types = new Map();
    for (const n of data.nodes) types.set(n.type, (types.get(n.type) || 0) + 1);
    return [...types.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8);
  }, [data]);

  const drawNode = useCallback((node, ctx, globalScale) => {
    const radius = 3 + Math.min(Math.sqrt(node.degree || 1) * 1.6, 10);
    ctx.beginPath();
    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI);
    ctx.fillStyle = colorForType(node.type);
    ctx.fill();
    // 라벨: 확대 시 또는 허브 노드만 표시해 가독성 유지
    if (globalScale > 1.15 || (node.degree || 0) >= 4) {
      const fontSize = Math.max(11 / globalScale, 2.6);
      ctx.font = `600 ${fontSize}px Pretendard, sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      const label = node.id.length > 16 ? node.id.slice(0, 15) + "…" : node.id;
      ctx.fillStyle = "rgba(22,35,59,0.85)";
      ctx.fillText(label, node.x, node.y + radius + 1.5);
    }
  }, []);

  const paintPointerArea = useCallback((node, color, ctx) => {
    const radius = 3 + Math.min(Math.sqrt(node.degree || 1) * 1.6, 10) + 4;
    ctx.beginPath();
    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    ctx.fill();
  }, []);

  return (
    <div className="graphview-page">
      <div className="page-head">
        <div>
          <h1>그래프 뷰</h1>
          <p className="muted">
            {focus ? (
              <>
                <b>{focus}</b> 중심 2-hop 이웃 · 노드를 클릭하면 그 엔티티 중심으로 이동합니다.
              </>
            ) : (
              "전체 지식 그래프 (내 직급 범위) · 노드 클릭 = 해당 엔티티 중심 탐색, 스크롤 = 확대"
            )}
          </p>
        </div>
        <div className="graph-stats">
          <span>노드 <b>{data.nodes.length}</b></span>
          <span>엣지 <b>{data.links.length}</b></span>
        </div>
      </div>

      <form className="graph-search" onSubmit={search}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="엔티티 검색 후 그 중심으로 보기 (비우고 검색하면 전체)"
        />
        <button className="btn primary" disabled={busy}>
          {busy ? "로딩…" : "탐색"}
        </button>
        {focus && (
          <button type="button" className="btn ghost" onClick={() => { setQuery(""); load(""); }}>
            전체 보기
          </button>
        )}
      </form>
      {error && <div className="error-box">{error}</div>}

      <div className="graph-legend">
        {typeLegend.map(([type, count]) => (
          <span key={type} className="legend-item">
            <span className="legend-dot" style={{ background: colorForType(type) }} />
            {type} ({count})
          </span>
        ))}
      </div>

      <div className="graph-canvas" ref={wrapRef}>
        {data.nodes.length === 0 && !busy ? (
          <div className="graph-empty muted">
            <p>표시할 그래프 데이터가 없습니다. 문서를 업로드하면 지식 그래프가 구축됩니다.</p>
          </div>
        ) : (
          <ForceGraph2D
            ref={graphRef}
            width={size.width}
            height={size.height}
            graphData={data}
            nodeCanvasObject={drawNode}
            nodePointerAreaPaint={paintPointerArea}
            nodeLabel={(n) => `${n.id} (${n.type})`}
            linkLabel={(l) => `${l.relation} — ${l.filename} p.${l.page}`}
            linkColor={() => "rgba(30,58,95,0.25)"}
            linkDirectionalArrowLength={3}
            linkDirectionalArrowRelPos={1}
            onNodeClick={onNodeClick}
            cooldownTicks={120}
            onEngineStop={onEngineStop}
            backgroundColor="#fbfbf9"
          />
        )}
      </div>
    </div>
  );
}
