# DataMaster

**사내 기밀문서를 위한 직급 기반 접근제어(RBAC) 문서 지식 에이전트 — B2B**

PPT·DOC·XLS·PDF를 업로드하면 VLM(Vision LLM)이 표·차트까지 파싱해 지식베이스를 구축하고,
LangGraph 에이전트가 **직원의 직급(사원→임원)에 따라 열람 가능한 문서만** 검색해 출처와 함께 답변합니다.

> Python · LangChain · LangGraph · FastAPI · OpenAI API · ChromaDB · **Neo4j(GraphRAG)** · React(Vite) · Docker

---

## 데모

**같은 질문, 다른 직급 — 권한 밖 문서는 검색 자체가 차단됩니다.**

| 임원 계정 | 사원 계정 (동일 질문) |
|---|---|
| ![임원: 출처 인용 답변](docs/screenshots/chat_executive.png) | ![사원: 접근 차단](docs/screenshots/chat_staff_blocked.png) |

**지식 그래프 뷰** — 문서에서 추출된 엔티티·관계를 인터랙티브로 탐색 (노드 클릭 = 중심 이동):

![지식 그래프 시각화](docs/screenshots/graph_view.png)

**문서 관리** — 업로드 → VLM 파싱 → 임베딩 → 그래프 추출, 단계별 진행률 표시:

![문서 관리](docs/screenshots/documents.png)

---

## 핵심 설계 포인트

### 1. 권한 필터는 프롬프트가 아니라 Retrieval 레벨에서 강제

사내 문서를 전부 한 벡터DB에 넣으면 사원이 임원용 문서를 질문 한 번으로 열람할 수 있습니다.
DataMaster는 벡터 검색 쿼리 자체에 직급 필터를 강제합니다:

```python
# app/rag/retriever.py — user_rank_level은 기본값 없는 필수 인자
vs.similarity_search_with_relevance_scores(
    query, k=k,
    filter={"min_rank_level": {"$lte": user_rank_level}},  # 직급 RBAC 강제 지점
)
```

권한 밖 문서의 청크는 **LLM 컨텍스트에 진입하는 일 자체가 없으므로**, 프롬프트 인젝션으로도 유출되지 않습니다.

| 직급 레벨 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| | 사원 | 대리 | 과장 | 차장 | 부장 | 임원 |

- 문서 업로드 시 `min_rank_level`(열람 가능 최소 직급) 지정 — 자기 직급보다 높게는 설정 불가
- 최초 가입자 = 관리자(임원), 이후 가입자 = 사원 → 관리자가 `/admin/users`로 승급
- 목록·상세 조회도 동일 규칙 적용 (권한 밖 문서는 존재 여부도 숨김)

### 2. VLM 문서 파싱 — 표·차트가 살아있는 인덱싱

텍스트 추출 기반 파서는 실적 차트, 예산 표, 조직도를 유실합니다.
DataMaster는 문서를 페이지 이미지로 렌더링한 뒤 Vision 모델로 파싱합니다:

```
PPT/DOC/XLS ──(LibreOffice headless)──▶ PDF ──(PyMuPDF)──▶ 페이지 PNG
    ──(OpenAI Vision)──▶ 구조화 마크다운 (표=MD table, 차트=수치 서술)
    ──(시맨틱 청킹)──▶ 임베딩 ──▶ ChromaDB (+직급 메타데이터)
```

### 3. 지식 그래프 (Neo4j) — GraphRAG

인덱싱 시 LLM이 각 페이지에서 엔티티(제품·부서·기능·부품 등)와 관계를 추출해 Neo4j에 저장합니다.

```
(LG전자 서비스 센터) -[연락처]-> (1544-7777)
(필터 교체) -[필요 시 연락처]-> (LG전자 서비스 센터)
```

- **RBAC 동일 적용**: 관계 엣지에 문서의 `min_rank_level`을 저장, 모든 그래프 조회에 직급 필터 강제
- **GraphRAG**: 채팅 검색 시 벡터 검색과 병행해 질의 엔티티의 1-hop 관계를 컨텍스트로 결합
- **탐색 UI**: "지식 그래프" 탭에서 엔티티 검색 → 관계·출처 테이블
- Neo4j 미가동 시 그래프 기능만 자동 비활성 (나머지 기능 정상 동작, fail-soft)

### 4. LangGraph State 워크플로우 — Self-Corrective RAG

```
router ─┬─ direct ────────────────────────────────► END
        └─ rag: retrieve(직급필터) → grade ─┬─ 관련↑ → generate(출처 인용) ─► END
                          ▲                └─ 관련↓ → rewrite_query ──┘
                          └──────── (재검색 루프, 최대 2회) 
```

- `TypedDict` 기반 AgentState에 직급 컨텍스트 포함, 매 요청 최신 직급 주입
- 검색 결과 관련성을 LLM이 평가(CRAG 스타일), 부족하면 쿼리 재작성 후 재검색
- 루프 상한 도달 시 환각 대신 "권한 범위 내 문서에서 확인할 수 없습니다" 정직 응답
- `SqliteSaver` checkpointer + `thread_id`(유저 스코프)로 멀티턴 대화 유지

---

## 실행 방법

### Docker (권장 — 프론트+백엔드 전체 스택)

```bash
cp .env.example .env   # OPENAI_API_KEY, JWT_SECRET 입력
docker compose -f deploy/docker-compose.yml up -d --build
```

| 주소 | 내용 |
|---|---|
| http://localhost:3000 | **React 웹 앱** (로그인/채팅/문서/직원관리) |
| http://localhost:8000/docs | Swagger UI (API 직접 호출) |

- `web` 컨테이너: React 빌드를 nginx로 서빙하며 `/api/*`를 백엔드로 프록시 (동일 오리진 → CORS 불필요)
- `api` 컨테이너: FastAPI + LibreOffice 포함 (오피스 문서 파싱까지 컨테이너만으로 동작)

### 로컬 개발

```bash
# 백엔드
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload           # :8000

# 프론트엔드 (별도 터미널)
cd frontend && npm install && npm run dev   # :5173 (→ /api를 :8000으로 프록시)
```

### 테스트

```bash
pytest
```

---

## API 요약

| 엔드포인트 | 메서드 | 설명 |
|---|---|---|
| `/auth/signup` `/auth/login` `/auth/me` | POST/GET | JWT 발급 (최초 가입자=관리자) |
| `/documents` | POST | 업로드(+열람등급) → 202, 백그라운드 VLM 인덱싱 |
| `/documents` | GET | 내 직급 이하 문서 목록 + 처리 상태 |
| `/documents/{id}` | GET/DELETE | 상세 / 삭제(업로더·관리자) |
| `/chat` | POST | 에이전트 질의 → 답변 + 출처 + thread_id (멀티턴) |
| `/admin/users` | GET/PATCH | 직원 목록 / 직급·권한 변경 (관리자) |
| `/health` | GET | 상태 점검 |

## 데모 시나리오 (RBAC 증명)

> 데모용 기밀문서 샘플: [`samples/restructuring_plan_exec_only.pdf`](samples/restructuring_plan_exec_only.pdf) (구조조정 계획 — 표 포함 1페이지)

1. `ceo@corp.com` 가입(→자동 임원·관리자), `staff@corp.com` 가입(→사원)
2. 임원 계정으로 샘플 PDF를 `min_rank_level=6`으로 업로드
3. 동일 질문 *"구조조정 계획이 뭐야?"*
   - **임원**: 문서 근거 + `[구조조정계획.pdf p.2]` 인용 답변
   - **사원**: 검색 자체에서 제외 → *"권한 범위 내 문서에서 확인할 수 없습니다"*
4. 관리자가 사원을 임원으로 승급 → 같은 질문에 즉시 답변 가능 (재인덱싱 불필요 — 필터는 쿼리 시점 평가)

## 프로젝트 구조

```
app/                   # FastAPI 백엔드
├── main.py            # 엔트리포인트
├── config.py          # 설정 + 직급 체계 정의
├── models.py          # SQLModel 테이블 + API 스키마
├── auth/              # JWT, bcrypt, 현재유저/관리자 의존성
├── api/               # documents / chat / admin / health
├── ingestion/         # converter → vlm_parser → chunker → indexer (백그라운드 파이프라인)
├── rag/               # 직급 필터 강제 retriever
└── agent/             # LangGraph StateGraph (state / prompts / graph)
frontend/              # React(Vite) 프론트엔드
├── src/pages/         # AuthPage / ChatPage / DocumentsPage / AdminPage
├── src/api.js         # JWT fetch 래퍼
└── nginx.conf         # 정적 서빙 + /api 프록시
```

## 향후 계획

- 하이브리드 검색 (BM25 + 형태소 분석, RRF 결합)
- `/chat` SSE 토큰 스트리밍
- RAGAS 기반 RAG 품질 평가 리포트
- 부서(팀) 권한 축 추가 — 직급 × 부서 매트릭스 권한
- pgvector 전환 (운영 규모 대응)
