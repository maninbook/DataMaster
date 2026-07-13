from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        settings.ensure_dirs()
        _engine = create_engine(
            f"sqlite:///{settings.sqlite_path}",
            connect_args={"check_same_thread": False},
        )
    return _engine


def init_db() -> None:
    from app import models  # noqa: F401 — 테이블 등록

    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    _migrate(engine)
    _fail_orphaned_documents(engine)


def _migrate(engine) -> None:
    """경량 마이그레이션: 기존 DB에 추가된 컬럼 반영 (SQLite ALTER ADD COLUMN)."""
    added_columns = {
        "document": [
            ("pages_done", "INTEGER NOT NULL DEFAULT 0"),
            ("phase", "TEXT NOT NULL DEFAULT 'convert'"),
        ],
    }
    with engine.connect() as conn:
        for table, columns in added_columns.items():
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            for name, ddl in columns:
                if name not in existing:
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
        conn.commit()


def _fail_orphaned_documents(engine) -> None:
    """서버 재시작으로 백그라운드 인덱싱이 중단된 문서를 실패 처리한다.
    (BackgroundTasks는 프로세스 메모리에서 실행되므로 재시작 시 유실됨)"""
    with engine.connect() as conn:
        conn.exec_driver_sql(
            "UPDATE document SET status='failed', "
            "error='서버 재시작으로 처리가 중단되었습니다. 재시도 버튼을 눌러 주세요.' "
            "WHERE status='processing'"
        )
        conn.commit()


def get_session() -> Generator[Session, None, None]:
    with Session(get_engine()) as session:
        yield session
