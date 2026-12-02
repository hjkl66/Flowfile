"""Oracle-specific behavior the generic dialect contract cannot express."""

import sqlglot

from shared.db_dialects import get_dialect
from shared.db_dialects.oracle import CLIENT_DIR_ENV, OracleDialect, find_client_lib_dir
from shared.sql_utils import get_sqlalchemy_uri

dialect = get_dialect("oracle")


def test_registered_as_oracle_with_oracledb_driver():
    assert isinstance(dialect, OracleDialect)
    assert dialect.sqlalchemy_driver == "oracle+oracledb"
    assert dialect.default_port == 1521
    assert dialect.file_based is False


def test_database_part_becomes_a_service_name():
    assert get_sqlalchemy_uri("oracle://u:p@h:1521/ORCLPDB1") == "oracle+oracledb://u:p@h:1521/?service_name=ORCLPDB1"


def test_uri_with_query_params_only_gains_the_driver_suffix():
    converted = get_sqlalchemy_uri("oracle://u:p@h:1521/X?service_name=X")
    assert converted == "oracle+oracledb://u:p@h:1521/X?service_name=X"


def test_uri_without_database_is_left_alone():
    assert get_sqlalchemy_uri("oracle://u:p@h:1521") == "oracle+oracledb://u:p@h:1521"


def test_limit_query_drops_as_before_a_table_alias():
    limited = dialect.limit_query("select * from (select * from t) as main_query", 1)
    assert " as main_query" not in limited
    assert limited == "SELECT * FROM (select * from (select * from t) main_query) WHERE ROWNUM <= 1"
    assert sqlglot.parse(limited, read="oracle")


def test_client_lib_dir_env_var_wins(tmp_path, monkeypatch):
    monkeypatch.setenv(CLIENT_DIR_ENV, str(tmp_path))
    assert find_client_lib_dir() == str(tmp_path)


def test_client_lib_dir_env_var_must_exist(tmp_path, monkeypatch):
    monkeypatch.setenv(CLIENT_DIR_ENV, str(tmp_path / "missing"))
    assert find_client_lib_dir() is None


def test_client_lib_dir_unset_falls_back_to_image_path(monkeypatch):
    monkeypatch.delenv(CLIENT_DIR_ENV, raising=False)
    found = find_client_lib_dir()
    assert found is None or found.startswith("/opt/oracle/instantclient")
