from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from src.modules.auth.infrastructure.models import Account as AccountModel
from src.modules.projects.infrastructure.models import Project as ProjectModel
from src.modules.projects.infrastructure.models import ProjectMember as ProjectMemberModel
from tests.integration.conftest import PROJECTS_URL, bearer

# Usados por las pruebas de projects


def create(client, token, **data):
    return client.post(PROJECTS_URL, json=data, headers=bearer(token)).json()


def get_project(client, token, project_id):
    return client.get(f"{PROJECTS_URL}/{project_id}", headers=bearer(token))


def add_member(db, project_name, username, role, left_at=None):
    project = db.scalar(select(ProjectModel).where(ProjectModel.name == project_name))
    account = db.scalar(select(AccountModel).where(AccountModel.username == username))
    db.add(
        ProjectMemberModel(
            project_id=project.id,
            user_id=account.user_id,
            role=role,
            joined_at=datetime.now(UTC),
            left_at=left_at,
        )
    )
    db.commit()


@pytest.fixture
def project(client, access_token):
    return create(client, access_token, name="Mi Proyecto")
