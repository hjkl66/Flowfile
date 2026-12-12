"""KingbaseES (人大金仓) dialect: the PostgreSQL wire protocol through psycopg2.

KingbaseES V8 speaks PostgreSQL's wire protocol and SQL, so the connection is a
postgres connection with its own scheme and default port (54321). Reads take the
SQLAlchemy leg only: connectorx resolves a backend by URI scheme and has no
``kingbase`` entry, while psycopg2 talks to the server unchanged.

Writes, fast schema and browsing inherit the generic SQLAlchemy paths
(``shared.db_reader``/``shared.db_writer`` and core's inspector fallback), so
PostgreSQL's ``LIMIT`` and ``sslmode``/``connect_timeout`` parameters apply —
``kingbase`` is a member of ``POSTGRES_FAMILY``.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, ClassVar

from shared.db_dialects.base import DbDialect

if TYPE_CHECKING:
    import polars as pl

logger = logging.getLogger(__name__)


class KingbaseDialect(DbDialect):
    name: ClassVar[str] = "kingbase"
    display_name: ClassVar[str] = "KingbaseES (人大金仓)"
    default_port: ClassVar[int | None] = 54321
    supports_ssl: ClassVar[bool] = True
    sqlalchemy_driver: ClassVar[str | None] = "postgresql+psycopg2"
    sqlglot_name: ClassVar[str] = "postgres"

    def is_available(self) -> bool:
        try:
            import psycopg2  # noqa: F401
        except ImportError:
            return False
        return True

    def read(
        self,
        query: str,
        uri: str,
        logger: logging.Logger,
        cancel_check: Callable[[], bool] | None = None,
    ) -> pl.DataFrame:
        from shared.db_reader import read_sql_sqlalchemy

        return read_sql_sqlalchemy(query, uri, logger, cancel_check=cancel_check)
