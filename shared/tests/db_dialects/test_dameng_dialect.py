"""Dameng DM8 dialect unit tests: metadata, URI wiring, row limit, probe query.

The generic contract legs run for dameng via test_dialect_contract.py. A live
server is not available in CI, so the read/write legs (dmPython through the
dmSQLAlchemy dialect) are exercised by the contract only when the optional
drivers are installed.
"""

import sqlglot

from shared.db_dialects import get_dialect
from shared.db_dialects.dameng import DamengDialect
from shared.sql_utils import construct_sql_uri, get_sqlalchemy_uri

dialect = get_dialect("dameng")


def test_registered_as_dameng_with_dmpython_driver():
    assert isinstance(dialect, DamengDialect)
    assert dialect.sqlalchemy_driver == "dm+dmPython"
    assert dialect.default_port == 5236
    assert dialect.file_based is False
    assert dialect.sqlglot_name == "oracle"
    assert dialect.probe_query == "SELECT 1 FROM DUAL"
    assert dialect.install_hint == "pip install dmPython dmSQLAlchemy"


def test_build_uri_maps_connect_timeout_to_the_driver_option():
    uri = construct_sql_uri(
        database_type="dameng",
        host="h",
        port=5236,
        username="u",
        password="p",
        database="sch",
        connect_timeout=10,
    )
    assert uri == "dameng://u:p@h:5236/sch?connection_timeout=10"


def test_sqlalchemy_uri_drops_the_database_path_and_keeps_options():
    assert (
        get_sqlalchemy_uri("dameng://u:p@h:5236/sch?connection_timeout=10")
        == "dm+dmPython://u:p@h:5236?connection_timeout=10"
    )
    assert get_sqlalchemy_uri("dameng://u:p@h:5236") == "dm+dmPython://u:p@h:5236"


def test_limit_query_uses_rownum_and_drops_as_before_a_table_alias():
    limited = dialect.limit_query("select * from (select * from t) as main_query", 3)
    assert " as main_query" not in limited
    assert limited == "SELECT * FROM (select * from (select * from t) main_query) WHERE ROWNUM <= 3"
    assert sqlglot.parse(limited, read="oracle")


def test_is_available_is_a_boolean():
    assert isinstance(dialect.is_available(), bool)
