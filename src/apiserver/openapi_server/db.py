"""Pooled access to the Cloud Platform database (dataflows/pipelines/topics).

The registration controller previously built an engine and a global connection
at import time (``READ UNCOMMITTED``, never closed). This module creates the
engine lazily, pools connections, and hands them out through a context manager
so they are always returned to the pool and committed/rolled back.
"""
import logging
import os
from contextlib import contextmanager

import sqlalchemy as db
from sqlalchemy import URL

logger = logging.getLogger(__name__)

_engine = None
_tables = {}


def _env(name, default=None):
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def get_engine():
    global _engine
    if _engine is None:
        _engine = db.create_engine(
            URL.create(
                "mysql+pymysql",
                username=_env("DB_USER"),
                password=_env("DB_PASSWORD"),
                host=_env("DB_IP"),
                port=int(_env("DB_PORT", "3306")),
                database=_env("DB_NAME"),
            ),
            pool_size=10,
            max_overflow=20,
            pool_recycle=1800,
            pool_pre_ping=True,
            isolation_level="READ COMMITTED",
        )
    return _engine


def get_table(name):
    if name not in _tables:
        _tables[name] = db.Table(name, db.MetaData(), autoload_with=get_engine())
    return _tables[name]


@contextmanager
def connection():
    conn = get_engine().connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
