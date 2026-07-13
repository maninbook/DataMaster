"""직급 RBAC 규칙 검증:
- 자기 직급보다 높은 열람등급 업로드 금지
- 문서 목록/조회는 자기 직급 이하 열람등급만
- 관리자 직급 변경 API 권한
"""
import io

from tests.conftest import signup_and_login

PDF_BYTES = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF"
)


def _upload(client, headers, filename="secret.pdf", min_rank_level=1):
    return client.post(
        "/documents",
        headers=headers,
        files={"file": (filename, io.BytesIO(PDF_BYTES), "application/pdf")},
        data={"min_rank_level": str(min_rank_level)},
    )


def test_staff_cannot_upload_above_own_rank(client):
    staff = signup_and_login(client, "rbac-staff@corp.com", "사원A")  # rank 1
    res = _upload(client, staff, min_rank_level=3)
    assert res.status_code == 403


def test_admin_can_upload_executive_document(client):
    admin = signup_and_login(client, "ceo@corp.com", "대표")  # 최초 가입자=임원(6)
    res = _upload(client, admin, filename="exec_only.pdf", min_rank_level=6)
    assert res.status_code == 202
    assert res.json()["min_rank_label"] == "임원"


def test_staff_cannot_see_executive_document(client):
    staff = signup_and_login(client, "rbac-staff@corp.com", "사원A")
    docs = client.get("/documents", headers=staff).json()
    assert all(d["min_rank_level"] <= 1 for d in docs)

    admin = signup_and_login(client, "ceo@corp.com", "대표")
    admin_docs = client.get("/documents", headers=admin).json()
    exec_docs = [d for d in admin_docs if d["min_rank_level"] == 6]
    assert exec_docs, "관리자 목록에는 임원 문서가 보여야 함"

    # 사원이 임원 문서 직접 조회 → 존재 여부도 숨김(404)
    res = client.get(f"/documents/{exec_docs[0]['id']}", headers=staff)
    assert res.status_code == 404


def test_admin_can_promote_user(client):
    admin = signup_and_login(client, "ceo@corp.com", "대표")
    users = client.get("/admin/users", headers=admin).json()
    staff = next(u for u in users if u["email"] == "rbac-staff@corp.com")

    res = client.patch(
        f"/admin/users/{staff['id']}", headers=admin, json={"rank_level": 3}
    )
    assert res.status_code == 200
    assert res.json()["rank_label"] == "과장"


def test_non_admin_cannot_access_admin_api(client):
    staff = signup_and_login(client, "rbac-staff@corp.com", "사원A")
    assert client.get("/admin/users", headers=staff).status_code == 403


def test_retriever_requires_rank_argument():
    """권한 필터 누락 사고 방지: user_rank_level은 기본값 없는 필수 인자."""
    import inspect

    from app.rag.retriever import retrieve

    sig = inspect.signature(retrieve)
    param = sig.parameters["user_rank_level"]
    assert param.default is inspect.Parameter.empty
