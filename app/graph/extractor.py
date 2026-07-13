"""페이지 마크다운에서 지식 그래프(엔티티·관계)를 LLM으로 추출."""
import logging

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.config import get_settings

logger = logging.getLogger(__name__)

EXTRACT_PROMPT = """당신은 사내 문서에서 지식 그래프를 구축하는 정보 추출기입니다.
주어진 문서 페이지에서 핵심 엔티티와 그들 사이의 관계를 추출하세요.

규칙:
1. 엔티티는 명사형 고유 개념: 제품/모델명, 조직/부서, 인물, 기능, 부품, 서비스, 수치 기준 등.
2. 관계는 문서에 명시적으로 드러난 것만 추출한다 (추측 금지).
3. 관계 유형은 간결한 한국어 동사/명사구: "포함한다", "담당한다", "연락처", "권장기간", "구성요소" 등.
4. 엔티티 이름은 문서 표기 그대로, 간결하게 (조사 제거).
5. 페이지당 최대 12개의 가장 중요한 관계만.
6. 의미 있는 관계가 없으면 빈 목록을 반환한다."""


class Relation(BaseModel):
    source: str = Field(description="출발 엔티티 이름")
    source_type: str = Field(description="출발 엔티티 유형 (제품/부서/인물/기능/부품/기타)")
    relation: str = Field(description="관계 유형 (간결한 한국어)")
    target: str = Field(description="도착 엔티티 이름")
    target_type: str = Field(description="도착 엔티티 유형")


class GraphExtraction(BaseModel):
    relations: list[Relation] = Field(default_factory=list)


def extract_page_graph(page_markdown: str) -> list[Relation]:
    text = (page_markdown or "").strip()
    if not text or text == "(빈 페이지)":
        return []
    settings = get_settings()
    llm = ChatOpenAI(model=settings.openai_agent_model, api_key=settings.openai_api_key)
    try:
        result = llm.with_structured_output(GraphExtraction).invoke(
            [SystemMessage(content=EXTRACT_PROMPT), HumanMessage(content=text[:8000])]
        )
        return result.relations
    except Exception as exc:  # 추출 실패는 페이지 단위로 무시 (인덱싱 전체를 막지 않음)
        logger.warning("graph extraction failed for a page: %s", exc)
        return []
