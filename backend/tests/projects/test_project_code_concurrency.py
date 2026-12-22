from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.modules.projects.models import Project, ProjectType
from app.modules.projects.schemas import ProjectCreate, ProjectTypeCreate
from app.modules.projects.service import create_project, create_project_type


def test_concurrent_project_code_generation(test_engine):
    suffix = uuid4().hex[:12].upper()

    with Session(test_engine) as setup_session:
        project_type = create_project_type(
            setup_session,
            ProjectTypeCreate(
                code=f"TEST_{suffix}",
                name="Concurrency Test",
            ),
        )
        project_type_id = project_type.id

    def create_one_project(index):
        with Session(test_engine) as session:
            project = create_project(
                session,
                ProjectCreate(
                    name=f"Concurrent Project {index}",
                    project_type_id=project_type_id,
                ),
            )
            return project.project_code

    try:
        with ThreadPoolExecutor(max_workers=5) as executor:
            codes = list(executor.map(create_one_project, range(5)))

        assert len(codes) == 5
        assert len(set(codes)) == 5

        expected_prefix = f"FRZ-{__import__('datetime').date.today().year}-"
        assert all(code.startswith(expected_prefix) for code in codes)

        numbers = sorted(int(code.split("-")[-1]) for code in codes)
        assert numbers == list(range(numbers[0], numbers[0] + 5))

    finally:
        with Session(test_engine) as cleanup_session:
            cleanup_session.execute(
                delete(Project).where(
                    Project.project_type_id == project_type_id
                )
            )
            cleanup_session.execute(
                delete(ProjectType).where(
                    ProjectType.id == project_type_id
                )
            )
            cleanup_session.commit()
