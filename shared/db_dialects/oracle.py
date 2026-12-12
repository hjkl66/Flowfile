"""Oracle dialect: python-oracledb (thin mode) through SQLAlchemy for reads and writes.

ConnectorX ships its Oracle backend behind a build feature, so reads take the
SQLAlchemy leg only (``shared.db_reader.read_sql_sqlalchemy``) and keep the
abandonable-thread/cancel semantics. Writes use the base SQLAlchemy Core insert
path.

The ``database`` field of a connection is treated as an Oracle **service name**,
the usual Easy Connect form (``host:port/service``), so
``oracle://u:p@h:1521/ORCLPDB1`` becomes
``oracle+oracledb://u:p@h:1521/?service_name=ORCLPDB1``. A URI that already
carries query parameters is passed through untouched, which is the escape hatch
for a SID or an advanced ``oracledb`` option.

Oracle has no ``LIMIT`` clause: ``limit_query`` wraps the statement and applies
``ROWNUM`` outside it (the shape that also keeps an inner ``ORDER BY``
meaningful). Oracle rejects ``AS`` before a table alias, so a trailing
``) as alias`` produced by the preview wrapper is normalised to ``) alias``.
"""

from __future__ import annotations

import glob
import logging
import os
import re
from collections.abc import Callable
from typing import TYPE_CHECKING, ClassVar

from shared.db_dialects.base import DbDialect

if TYPE_CHECKING:
    import polars as pl

logger = logging.getLogger(__name__)

_AS_ALIAS_TAIL = re.compile(r"\)\s+as\s+([A-Za-z_]\w*)\s*$", re.IGNORECASE)

CLIENT_DIR_ENV = "FLOWFILE_ORACLE_CLIENT_LIB_DIR"
_CLIENT_DIR_GLOB = "/opt/oracle/instantclient*"

_client_mode_checked = False


def find_client_lib_dir() -> str | None:
    """Directory of an Oracle Instant Client install, or None.

    thin mode refuses servers older than 12.1 (``DPY-3010``), so an 11g server
    needs a client: the explicit env var first, then the image's install path.
    """
    explicit = os.environ.get(CLIENT_DIR_ENV, "").strip()
    if explicit:
        return explicit if os.path.isdir(explicit) else None
    for path in sorted(glob.glob(_CLIENT_DIR_GLOB), reverse=True):
        if os.path.isfile(os.path.join(path, "libclntsh.so")):
            return path
    return None


def _ensure_client_mode() -> None:
    """Switch python-oracledb to thick mode once, when a client is installed."""
    global _client_mode_checked
    if _client_mode_checked:
        return
    try:
        import oracledb

        if not oracledb.is_thin_mode():
            _client_mode_checked = True
            return
        lib_dir = find_client_lib_dir()
        if lib_dir:
            oracledb.init_oracle_client(lib_dir=lib_dir)
            logger.info("Oracle Instant Client loaded from %s", lib_dir)
        else:
            logger.debug("No Oracle Instant Client found; staying in thin mode")
        _client_mode_checked = True
    except Exception as exc:  # noqa: BLE001 - thin mode remains usable for 12.1+
        # Not cached: a client that failed to load once (partial install, missing
        # libaio) must not pin the whole process to thin mode, which cannot talk
        # to a pre-12.1 server at all.
        logger.warning("Could not start the Oracle client (thick mode): %s", exc)



class OracleDialect(DbDialect):
    name: ClassVar[str] = "oracle"
    display_name: ClassVar[str] = "Oracle"
    default_port: ClassVar[int | None] = 1521
    supports_ssl: ClassVar[bool] = False
    sqlalchemy_driver: ClassVar[str | None] = "oracle+oracledb"
    sqlglot_name: ClassVar[str] = "oracle"
    install_hint: ClassVar[str | None] = "pip install oracledb"
    probe_query: ClassVar[str] = "SELECT 1 FROM DUAL"

    def is_available(self) -> bool:
        try:
            import oracledb  # noqa: F401
        except ImportError:
            return False
        return True

    def sqlalchemy_uri(self, uri: str) -> str:
        _ensure_client_mode()
        converted = super().sqlalchemy_uri(uri)
        prefix, sep, rest = converted.partition("://")
        if not sep or "/" not in rest:
            return converted
        authority, _, service = rest.partition("/")
        if not service or "?" in service or not authority:
            return converted
        return f"{prefix}://{authority}/?service_name={service}"

    @staticmethod
    def _configure_driver() -> None:
        # CLOB/BLOB as LOB handles would land in an Object column; the thin driver
        # can hand back str/bytes instead.
        try:
            import oracledb

            oracledb.defaults.fetch_lobs = False
        except Exception as exc:  # noqa: BLE001 - a driver pref we can live without
            logger.debug("Could not disable oracledb LOB fetching: %s", exc)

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

        self._configure_driver()
        _ensure_client_mode()
        return read_sql_sqlalchemy(query, uri, logger, cancel_check=cancel_check)
