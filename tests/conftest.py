import os
from urllib.parse import urlparse

import pytest

from airstream import db
from airstream.config import load_env


@pytest.fixture
def database():
    load_env()
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    if not urlparse(url).path.endswith("_test"):
        pytest.fail("refusing to wipe a database whose name does not end in _test")
    with db.connect(url) as conn:
        conn.execute("DROP SCHEMA IF EXISTS raw, ops, staging, analytics CASCADE")
        db.migrate(conn)
        yield url, conn
