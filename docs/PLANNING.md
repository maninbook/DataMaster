# DataMaster — 개발 기획서 (v2)

> **사내 기밀문서를 위한 직급 기반 접근제어(RBAC) 문서 지식 에이전트 — B2B SaaS**
> VLM 문서 파싱 · RAG · LangGraph State 워크플로우 · FastAPI + JWT · OpenAI API

작성일: 2026-07-13 (v2: OpenAI 전환 + B2B 직급 접근제어 반영) · 목적: 포트폴리오 (AI 에이전트 개발·납품 상주 프로젝트 지원용)

---

## 1. 프로젝트 개요

### 1.1 한 줄 소개

기업이 **기밀 등급이 섞인 사내 문서**(PPT·DOC·XLS·PDF)를 업로드하면, VLM이 표·차트까지 파싱해 지식베이스를 구축하고, **직원의 직급(사원→임원)에 따라 열람 가능한 문서만 검색·답변**하는 B2B 문서 Q&A 에이전트.

### 1.2 왜 이 주제인가 (B2B 문제의식)

1. **시각 정보 유실**: 기업 문서의 핵심(실적 차트, 예산 표, 조직도)은 텍스트 추출 기반 RAG가 놓친다 → 페이지를 이미지로 렌더링해 VLM으로 파싱.
2. **기밀 유출 리스크**: 사내 문서를 전부 한 벡터DB에 넣으면, 사원이 임원용 구조조정 문서를 질문 한 번으로 열람하게 된다. **B2B 도입의 최대 걸림돌은 성능이 아니라 권한이다.**
3. 본 프로젝트의 핵심 설계: **권한 필터를 프롬프트가 아니라 retrieval 레벨에서 강제**한다. 벡터 검색 쿼리 자체에 `min_rank_level <= 사용자 직급` 필터가 걸리므로, LLM은 권한 밖 문서를 컨텍스트로 받는 일 자체가 없다 → 프롬프트 인젝션으로도 유출 불가.

### 1.3 공고 요구 역량 ↔ 구현 매핑

| 공고 요구 사항 | 본 프로젝트에서의 증명 포인트 |
|---|---|
| LangChain / LangGraph 기반 AI 에이전트 설계·개발 | LangGraph `StateGraph` 멀티노드 에이전트 (라우팅 → 권한필터 검색 → 문서평가 → 재검색 루프 → 답변생성) |
| LLM/Prompt 설계 및 State 기반 워크플로우 개발 | `TypedDict` AgentState 설계(직급 컨텍스트 포함), 노드별 프롬프트 분리, conditional edge, checkpointer 멀티턴 |
| VLM 기반 문서(PPT, DOC, XLS 등) 파싱·처리 모듈 | LibreOffice 변환 → 페이지 이미지 → OpenAI Vision 파싱 → 구조화 마크다운(표=MD table, 차트=수치 서술) |
| RAG / 문서 Retrieval 파이프라인 구현 | 시맨틱 청킹, 메타데이터 기반 권한 필터 검색, 관련성 평가(CRAG 스타일 self-correction), 출처 인용 |
| FastAPI 기반 백엔드 API, 인증, 배포/운영 | JWT 인증 + **직급 RBAC**, 문서 CRUD, 백그라운드 인덱싱, 관리자 API, Docker Compose, healthcheck |

---

## 2. 직급 기반 접근제어 (RBAC) 설계 — 본 프로젝트의 차별점

### 2.1 직급 체계

숫자 레벨로 서열화 (설정으로 변경 가능):

| 레벨 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| 직급 | 사원 | 대리 | 과장 | 차장 | 부장 | 임원 |

### 2.2 접근 규칙

| 규칙 | 내용 |
|---|---|
| 문서 열람 등급 | 업로드 시 `min_rank_level`(열람 가능 최소 직급) 지정. 예: `min_rank_level=3` → 과장 이상만 검색/열람 |
| 업로드 제약 | 자신의 직급보다 높은 등급의 문서는 업로드 불가 (자기가 못 보는 문서를 만들 수 없음) |
| 검색(RAG) 필터 | 벡터 검색 `where` 필터에 `min_rank_level <= user.rank_level` 강제 → **권한 밖 청크는 LLM 컨텍스트에 진입 불가** |
| 목록/삭제 | 목록: 자기 직급 이하 문서만 노출. 삭제: 업로더 본인 또는 관리자 |
| 관리자 | 최초 가입자 = 관리자(임원). 관리자는 직원 직급 변경 API 보유 |

### 2.3 시연 시나리오 (RBAC 증명)

동일 질문 *"구조조정 계획이 뭐야?"* 를:
- **임원 계정** → 임원 등급 문서에서 검색되어 출처와 함께 답변
- **사원 계정** → 해당 문서가 검색 자체에서 제외 → "권한 범위 내 문서에서 확인할 수 없습니다"

---

## 3. 시스템 아키텍처

```
                        ┌────────────────────────────────────────────────────┐
                        │                 FastAPI Backend                     │
  Client ── JWT(직급) ─▶ │  /auth  /documents  /chat  /admin/users  /health   │
                        └──────┬──────────────────────────┬──────────────────┘
                               │ 업로드(+min_rank)          │ 질의(+user rank)
                               ▼                          ▼
                 ┌─────────────────────────┐   ┌────────────────────────────┐
                 │  Ingestion Pipeline     │   │  LangGraph Agent            │
                 │  (BackgroundTasks)      │   │  router ─ direct 답변       │
                 │  1. 문서 → PDF(LibreOffice)│   │    └ rag: retrieve ◀──┐    │
                 │  2. PDF → 페이지 이미지    │   │        (rank 필터 검색) │    │
                 │     (PyMuPDF)           │   │       grade_documents  │    │
                 │  3. VLM 파싱(OpenAI Vision)│  │        ├ 관련↑ generate │    │
                 │  4. 청킹                 │   │        └ 관련↓ rewrite ─┘    │
                 │  5. 임베딩+저장(+rank 메타)│   │       (루프 ≤2회)            │
                 └───────────┬─────────────┘   │  checkpointer(SQLite)       │
                             ▼                 └──────────┬─────────────────┘
                 ┌────────────────────────────────────────▼──┐
                 │  Storage: ChromaDB(벡터+rank 메타)          │
                 │           SQLite(유저·직급·문서메타·세션)     │
                 └────────────────────────────────────────────┘
```

---

## 4. 기술 스택 (v2 — OpenAI 기반)

| 영역 | 선택 | 근거 |
|---|---|---|
| 언어 | Python 3.12 | 공고 필수 |
| 에이전트 | LangGraph `StateGraph` + `SqliteSaver` checkpointer | 공고 필수. State 설계·조건부 분기·멀티턴 |
| LLM 프레임워크 | LangChain (`langchain-openai`) | 공고 필수 |
| LLM / VLM | OpenAI (기본 `gpt-4o-mini`, env로 상위 모델 교체 가능) | Vision 입력 지원, 저비용 데모. `OPENAI_VLM_MODEL` / `OPENAI_AGENT_MODEL` 분리 설정 |
| 임베딩 | OpenAI `text-embedding-3-small` | 한국어 포함 다국어, 로컬 GPU 불필요 → 배포 이미지 경량 |
| 벡터 DB | ChromaDB (persistent) + 메타데이터 `where` 필터 | RBAC 필터를 검색 레벨에서 강제 |
| 문서 변환 | LibreOffice headless(office→PDF) + PyMuPDF(PDF→이미지) | poppler 등 시스템 의존성 최소화 |
| 백엔드 | FastAPI + Uvicorn, SQLModel(SQLite) | 공고 필수. async, BackgroundTasks |
| 인증 | OAuth2 Password Flow + JWT(`pyjwt`) + bcrypt | 공고 "인증" + 직급 클레임 |
| 배포 | Docker + docker-compose, healthcheck | 공고 "배포/운영" |

MVP 이후 확장: 하이브리드 검색(BM25+kiwi 형태소, RRF), SSE 토큰 스트리밍, RAGAS 평가, pgvector 전환, 부서 단위 권한 축 추가(직급×부서 매트릭스).

---

## 5. MVP 범위 정의

### 포함 (이번 구현)

- [x] JWT 인증 (회원가입/로그인, 최초 가입자=관리자)
- [x] 직급 RBAC: 유저 직급, 문서 열람등급, 검색 필터 강제, 관리자 직급변경 API
- [x] 문서 업로드 → 백그라운드 VLM 파싱·인덱싱 (pdf/pptx/docx/xlsx), 상태 추적
- [x] LangGraph 에이전트: router → retrieve(권한필터) → grade → rewrite 루프 → generate(출처 인용), thread_id 멀티턴
- [x] `/chat` API (동기 JSON + 출처 반환), `/health`
- [x] pytest (인증·RBAC 핵심 로직), Dockerfile + compose, README

### 제외 (다음 단계)

- SSE 스트리밍, 하이브리드 검색, 프론트엔드 UI(Swagger로 시연), RAGAS 평가, 부서 권한 축

---

## 6. 저장소 구조

```
DataMaster/
├── app/
│   ├── main.py               # FastAPI 엔트리포인트
│   ├── config.py             # 설정(pydantic-settings), 직급 정의
│   ├── db.py                 # SQLite 세션
│   ├── models.py             # SQLModel 테이블 + Pydantic 스키마
│   ├── auth/                 # JWT, bcrypt, 의존성(현재유저/관리자)
│   ├── api/                  # documents / chat / admin / health 라우터
│   ├── ingestion/            # converter / vlm_parser / chunker / indexer / pipeline
│   ├── rag/                  # retriever (권한 필터 검색)
│   └── agent/                # state / prompts / graph
├── tests/                    # 인증, RBAC 테스트
├── deploy/                   # Dockerfile, docker-compose.yml
├── docs/                     # PLANNING.md(본 문서)
├── .env.example
├── requirements.txt
└── README.md
```

---

## 7. 리스크 및 대응

| 리스크 | 대응 |
|---|---|
| VLM 파싱 비용 | 기본 모델 gpt-4o-mini, 페이지 이미지 해상도 제한, 파일 해시 캐싱(확장) |
| LibreOffice 미설치 환경 | PDF는 PyMuPDF만으로 처리 가능. office 포맷은 미설치 시 `failed` + 안내 메시지. Docker 이미지엔 포함 |
| 권한 필터 누락 사고 | 필터를 retriever 함수 시그니처에 필수 인자로 강제(기본값 없음) + RBAC 단위 테스트 |
| 한국어 검색 품질 | text-embedding-3-small 다국어 + (확장) BM25 하이브리드 |
