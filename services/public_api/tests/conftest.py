"""Each database test gets an isolated schema; never truncate shared data."""
import os
from uuid import uuid4
import pytest
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

@pytest.fixture(autouse=True)
def isolated_database_schema(monkeypatch):
    url=os.getenv('S3GEO_TEST_DATABASE_URL')
    if not url:yield;return
    schema='test_'+uuid4().hex
    with psycopg.connect(url,autocommit=True) as connection:
        connection.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    monkeypatch.setenv('S3GEO_TEST_DATABASE_URL',make_conninfo(url,options='-c search_path='+schema))
    try:yield
    finally:
        with psycopg.connect(url,autocommit=True) as connection:
            connection.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
