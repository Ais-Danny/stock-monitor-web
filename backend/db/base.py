"""数据库连接与 Session 管理（SQLAlchemy 2.x）。"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import Session, sessionmaker


class Database:
    """一个应用实例对应一个 Database；测试可创建独立临时库。"""

    def __init__(self, url: str, data_dir: Path | None = None):
        self.url = url
        if url.startswith("sqlite") and data_dir is not None:
            data_dir.mkdir(parents=True, exist_ok=True)

        if url.startswith("sqlite"):
            self.engine = create_engine(
                url,
                connect_args={"check_same_thread": False, "timeout": 15},
                pool_pre_ping=True,
            )

            @event.listens_for(self.engine, "connect")
            def _sqlite_pragmas(dbapi_conn, _record):  # noqa: ANN001
                cursor = dbapi_conn.cursor()
                try:
                    cursor.execute("PRAGMA foreign_keys=ON")
                    cursor.execute("PRAGMA journal_mode=WAL")
                    cursor.execute("PRAGMA synchronous=NORMAL")
                    cursor.execute("PRAGMA busy_timeout=15000")
                finally:
                    cursor.close()

        else:
            self.engine = create_engine(
                url,
                pool_pre_ping=True,
                pool_recycle=3600,
            )

        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.SessionLocal()
        try:
            yield session
        finally:
            session.close()

    def create_all(self) -> None:
        from .models import Base

        Base.metadata.create_all(self.engine)

    def drop_all(self) -> None:
        from .models import Base

        Base.metadata.drop_all(self.engine)

    def has_table(self, name: str) -> bool:
        return inspect(self.engine).has_table(name)

    def check_schema(self) -> None:
        if not self.has_table("users"):
            raise RuntimeError(
                "数据库尚未初始化，请先执行：alembic upgrade head"
            )

    def dispose(self) -> None:
        self.engine.dispose()
