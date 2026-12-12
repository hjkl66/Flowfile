"""KingbaseES dialect unit tests: metadata and the PostgreSQL-compatible wiring.

KingbaseES speaks PostgreSQL's wire protocol, so the tests pin the pieces that
make Flowfile treat it as a postgres-family database with its own scheme and
default port. The generic contract legs run via test_dialect_contract.py.
"""

import sqlglot

from shared.db_dialects import POSTGRES_FAMILY, get_dialect
from shared.db_dialects.kingbase import KingbaseDialect
from shared.sql_utils import construct_sql_uri, get_sqlalchemy_uri

dialect = get_dialect("kingbase")


def test_registered_as_kingbase_with_psycopg2_driver():
    assert isinstance(dialect, KingbaseDialect)
    assert dialect.sqlalchemy_driver == "postgresql+psycopg2"
    assert dialect.default_port == 54321
    assert dialect.supports_ssl is True
    assert dialect.file_based is False
    assert dialect.sqlglot_name == "postgres"
    assert dialect.is_available() is True, "psycopg2-binary is a main dependency; the dialect must be available"


def test_kingbase_is_postgres_family_so_ssl_and_timeout_params_apply():
    assert "kingbase" in POSTGRES_FAMILY
    uri = construct_sql_uri(
        database_type="kingbase",
        host="h",
        port=54321,
        username="u",
        password="p",
        database="db",
        ssl_enabled=True,
        connect_timeout=5,
    )
    assert uri == "kingbase://u:p@h:54321/db?sslmode=require&connect_timeout=5"


def test_sqlalchemy_uri_uses_psycopg2_driver():
    assert get_sqlalchemy_uri("kingbase://u:p@h:54321/d") == "postgresql+psycopg2://u:p@h:54321/d"


def test_limit_query_is_plain_limit():
    limited = dialect.limit_query("SELECT a FROM t", 5)
    assert limited == "SELECT a FROM t LIMIT 5"
    assert sqlglot.parse(limited, read="postgres")
