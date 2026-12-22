import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import settings


@pytest.fixture(scope="session")
def test_engine():
    if settings.POSTGRES_DB != "structural_design_agent_test":
        raise RuntimeError(
            "Tests must run against structural_design_agent_test."
        )

    engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,
    )

    yield engine
    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    connection = test_engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
