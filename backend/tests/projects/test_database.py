from sqlalchemy import text


def test_database_connection(db_session):
    database_name = db_session.scalar(text("SELECT current_database()"))
    assert database_name == "structural_design_agent_test"
