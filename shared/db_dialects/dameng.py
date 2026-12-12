"""Dameng DM8 (达梦) dialect: dmPython through SQLAlchemy, via the dmSQLAlchemy dialect.

Dameng ships two pieces on PyPI: ``dmPython`` (the native DB-API driver, binary
wheels for Linux x86_64/aarch64 and Windows) and ``dmSQLAlchemy`` (its
SQLAlchemy 2.x dialect, registered as ``dm+dmPython``). Both are optional: an
install without them reports the dialect as not installed, and the connection
form shows the install line instead of offering it.

connectorx has no Dameng backend, so reads take the SQLAlchemy leg only
(``shared.db_reader.read_sql_sqlalchemy``) and keep the abandonable-thread/cancel
semantics. Writes, fast schema and browsing use the generic SQLAlchemy paths.

DM has no per-connection database the way PostgreSQL does — one instance holds
schemas, and a table is addressed as ``schema.table`` — so the URL's path is
dropped before it reaches dmSQLAlchemy; a node's schema selection still travels
in the table name. DM8 has no ``LIMIT`` in its Oracle-compatible default mode,
so the row limit uses ``ROWNUM``.

The wheel's DPI links against its bundled ``dmssl`` copies of libssl/libcrypto and
looks them up on the loader's path, so ``LD_LIBRARY_PATH`` must name that
directory before the process starts (the Docker images set it; a pip install must
export ``$(python -c "import site; print(site.getsitepackages()[0])")/dmssl``).
Without it the driver fails with ``[CODE:-70089] Encryption module failed to
load``.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from typing import TYPE_CHECKING, ClassVar
from urllib.parse import urlsplit

from shared.db_dialects.base import DbDialect

if TYPE_CHECKING:
    import polars as pl

logger = logging.getLogger(__name__)

_AS_ALIAS_TAIL = re.compile(r"\)\s+as\s+([A-Za-z_]\w*)\s*$", re.IGNORECASE)


class DamengDialect(DbDialect):
    name: ClassVar[str] = "dameng"
    display_name: ClassVar[str] = "Dameng (达梦)"
    default_port: ClassVar[int | None] = 5236
    supports_ssl: ClassVar[bool] = False
    sqlalchemy_driver: ClassVar[str | None] = "dm+dmPython"
    sqlglot_name: ClassVar[str] = "oracle"
    install_hint: ClassVar[str | None] = "pip install dmPython dmSQLAlchemy"
    probe_query: ClassVar[str] = "SELECT 1 FROM DUAL"

    def is_available(self) -> bool:
        try:
            import dmPython  # noqa: F401
            import dmSQLAlchemy.dmpython  # noqa: F401
        except ImportError:
            return False
        return True

    def build_uri(self, *, connect_timeout: int | None = None, **kwargs) -> str:
        if connect_timeout is not None:
            kwargs.setdefault("connection_timeout", connect_timeout)
        return super().build_uri(connect_timeout=None, **kwargs)

    def sqlalchemy_uri(self, uri: str) -> str:
        converted = super().sqlalchemy_uri(uri)
        # Keep the driver's mixed-case name (``dm+dmPython``): urlsplit lowercases the scheme.
        prefix, sep, rest = converted.partition("://")
        if not sep:
            return converted
        parts = urlsplit(f"x://{rest}")
        query = f"?{parts.query}" if parts.query else ""
        return f"{prefix}://{parts.netloc}{query}"

    def limit_query(self, select_sql: str, n: int) -> str:
        sql = _AS_ALIAS_TAIL.sub(r") \1", select_sql.strip())
        return f"SELECT * FROM ({sql}) WHERE ROWNUM <= {n}"

    def read(
        self,
        query: str,
        uri: str,
        logger: logging.Logger,
        cancel_check: Callable[[], bool] | None = None,
    ) -> pl.DataFrame:
        from shared.db_reader import read_sql_sqlalchemy

        return read_sql_sqlalchemy(query, uri, logger, cancel_check=cancel_check)
