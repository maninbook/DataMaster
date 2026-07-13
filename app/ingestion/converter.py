"""문서를 페이지별 PNG 이미지로 변환.

- PDF: PyMuPDF로 직접 렌더링 (시스템 의존성 없음)
- PPT/DOC/XLS 계열: LibreOffice headless로 PDF 변환 후 렌더링
"""
import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

import fitz  # PyMuPDF

from app.config import get_settings

OFFICE_EXTENSIONS = {".pptx", ".ppt", ".docx", ".doc", ".xlsx", ".xls"}
SUPPORTED_EXTENSIONS = OFFICE_EXTENSIONS | {".pdf"}

RENDER_ZOOM = 2.0  # 72dpi * 2 = 144dpi


class ConversionError(Exception):
    pass


def _find_soffice() -> str | None:
    for name in ("soffice", "libreoffice"):
        path = shutil.which(name)
        if path:
            return path
    # macOS 기본 설치 경로
    mac_path = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    if mac_path.exists():
        return str(mac_path)
    return None


def _office_to_pdf(source: Path) -> Path:
    soffice = _find_soffice()
    if soffice is None:
        raise ConversionError(
            "LibreOffice가 설치되어 있지 않아 오피스 문서를 변환할 수 없습니다. "
            "PDF로 변환 후 업로드하거나 LibreOffice를 설치하세요."
        )
    out_dir = Path(tempfile.mkdtemp(prefix="datamaster_"))
    result = subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), str(source)],
        capture_output=True,
        timeout=180,
    )
    pdf_path = out_dir / (source.stem + ".pdf")
    if result.returncode != 0 or not pdf_path.exists():
        raise ConversionError(f"LibreOffice 변환 실패: {result.stderr.decode(errors='ignore')[:500]}")
    return pdf_path


def document_to_page_images(source: Path) -> list[str]:
    """문서를 페이지별 base64 PNG 문자열 리스트로 변환한다."""
    ext = source.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ConversionError(f"지원하지 않는 형식입니다: {ext}")

    pdf_path = source if ext == ".pdf" else _office_to_pdf(source)

    max_pages = get_settings().max_pages
    images: list[str] = []
    with fitz.open(pdf_path) as doc:
        if doc.page_count > max_pages:
            raise ConversionError(
                f"페이지 수 초과: {doc.page_count}p > 최대 {max_pages}p (MAX_PAGES 환경변수로 조정 가능)"
            )
        matrix = fitz.Matrix(RENDER_ZOOM, RENDER_ZOOM)
        for page in doc:
            pix = page.get_pixmap(matrix=matrix)
            images.append(base64.b64encode(pix.tobytes("png")).decode())
    return images
