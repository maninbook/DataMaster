"""페이지 이미지를 VLM(OpenAI Vision)으로 구조화 마크다운으로 파싱."""
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from app.config import get_settings

VLM_PARSE_PROMPT = """이 이미지는 사내 문서의 한 페이지입니다. 페이지 내용을 구조화된 마크다운으로 변환하세요.

규칙:
1. 표는 반드시 마크다운 테이블로 변환하고, 셀 값을 정확히 옮긴다.
2. 차트/그래프는 제목, 축, 주요 수치, 추세를 텍스트로 상세히 서술한다.
3. 다이어그램/조직도는 구조와 관계를 텍스트로 서술한다.
4. 원본 레이아웃 순서를 유지하고, 제목은 마크다운 헤더(#, ##)로 표현한다.
5. 내용을 요약하거나 생략하지 않는다.
6. 설명이나 코멘트 없이 변환된 마크다운만 출력한다.
7. 빈 페이지면 "(빈 페이지)"만 출력한다."""


def _vlm() -> ChatOpenAI:
    settings = get_settings()
    return ChatOpenAI(model=settings.openai_vlm_model, api_key=settings.openai_api_key, max_tokens=4096)


import re

_FENCE_LINE = re.compile(r"^```[a-zA-Z]*\s*$", re.MULTILINE)


def _strip_code_fence(text: str) -> str:
    """모델이 지시를 어기고 넣는 ``` 코드펜스를 제거한다.
    (업무 문서 파싱 결과에 정당한 코드펜스가 존재할 일은 없다고 가정)"""
    stripped = text.strip()
    if stripped.startswith("```"):
        first_newline = stripped.find("\n")
        if first_newline != -1:
            stripped = stripped[first_newline + 1 :]
    stripped = _FENCE_LINE.sub("", stripped)  # 단독 펜스 라인
    stripped = stripped.replace("```", "")     # 문장 중간 잔여 펜스
    return stripped.strip()


def parse_page_image(image_b64: str) -> str:
    """단일 페이지 이미지(base64 PNG)를 마크다운으로 파싱."""
    message = HumanMessage(
        content=[
            {"type": "text", "text": VLM_PARSE_PROMPT},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
        ]
    )
    response = _vlm().invoke([message])
    text = response.content if isinstance(response.content, str) else str(response.content)
    return _strip_code_fence(text)
