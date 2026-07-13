from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# 직급 체계: 레벨이 높을수록 상위 직급. 문서의 min_rank_level 이상 직급만 열람 가능.
RANK_LABELS: dict[int, str] = {
    1: "사원",
    2: "대리",
    3: "과장",
    4: "차장",
    5: "부장",
    6: "임원",
}
MIN_RANK = min(RANK_LABELS)
MAX_RANK = max(RANK_LABELS)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openai_api_key: str = ""
    # 실제 사용 모델은 .env(OPENAI_VLM_MODEL 등)로 지정. 실측 벤치마크상 gpt-4.1-mini가
    # 소형 글자 OCR 정확도·이미지 토큰 비용(~1/10) 모두 우위 → .env.example 기본값은 gpt-4.1-mini
    openai_vlm_model: str = "gpt-4o-mini"
    openai_agent_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    data_dir: Path = Path("./data")

    # RAG 파라미터
    retrieval_k: int = 6
    chunk_size: int = 1200
    chunk_overlap: int = 150
    max_query_rewrites: int = 2

    # 인덱싱 파라미터
    max_pages: int = 100  # 문서당 최대 페이지 수 (VLM 파싱 비용 가드)
    vlm_concurrency: int = 8  # VLM 페이지 병렬 파싱 동시 요청 수
    render_zoom: float = 3.0  # 페이지 렌더링 배율 (72dpi 기준 ×3 = 216dpi, 작은 글자 OCR용)

    # 지식 그래프 (Neo4j)
    graph_enabled: bool = True  # Neo4j 미가동 시 자동으로 비활성 (fail-soft)
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "datamaster-graph"

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    @property
    def sqlite_path(self) -> Path:
        return self.data_dir / "datamaster.db"

    @property
    def checkpoint_path(self) -> Path:
        return self.data_dir / "agent_checkpoints.db"

    def ensure_dirs(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
