"""KingbaseES dialect behavior against a real PostgreSQL-wire server.

No KingbaseES server is available in CI, so the psycopg2 read path and the
SqlSource integration are exercised against the Postgres Docker fixture through a
``kingbase://`` URI: KingbaseES speaks PostgreSQL's wire protocol, and the
dialect only rewrites the scheme to psycopg2.
"""

import logging

import pytest

from flowfile_core.flowfile.sources.external_sources.sql_source.sql_source import SqlSource
from shared.db_dialects import get_dialect, read_sql

try:
    from test_utils.postgres.fixtures import can_connect_to_db, is_docker_available
except ImportError:
    import os
    import sys

    sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
    from test_utils.postgres.fixtures import can_connect_to_db, is_docker_available

KINGBASE_URI = "kingbase://testuser:testpass@localhost:5433/testdb"

pytestmark = pytest.mark.skipif(
    not is_docker_available() or not can_connect_to_db(),
    reason="PostgreSQL Docker container is not available or not running",
)

logger = logging.getLogger(__name__)
dialect = get_dialect("kingbase")


def test_read_sql_entrypoint_resolves_kingbase_from_scheme():
    df = read_sql(
        dialect.limit_query("SELECT id, title FROM public.movies", 5),
        KINGBASE_URI,
        logger,
        database_type="kingbase",
    )
    assert df.shape == (5, 2)


def test_sql_source_table_mode_reads_through_the_sqlalchemy_inspector():
    source = SqlSource(
        connection_string=KINGBASE_URI, table_name="movies", schema_name="public", database_type="kingbase"
    )
    source.validate()
    columns = {column.name: column.data_type for column in source.get_flow_file_columns()}
    assert columns, "the inspector must return the table's columns"
    assert len(list(source.get_sample(2))) == 2


def test_sql_source_query_mode_predicts_real_types():
    source = SqlSource(
        connection_string=KINGBASE_URI,
        query="SELECT id, title FROM public.movies",
        database_type="kingbase",
    )
    source.validate()
    columns = {column.name: column.data_type for column in source.get_flow_file_columns()}
    assert "id" in columns and "title" in columns
