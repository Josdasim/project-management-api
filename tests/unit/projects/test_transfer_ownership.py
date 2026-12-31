from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.auth.public import AccountStatus
from src.modules.projects.application.services.transfer_ownership import (
    TransferOwnershipService,
)
from src.modules.projects.domain.entities import Project, ProjectMember
from src.modules.projects.domain.enums import ProjectRole
from src.modules.projects.domain.exceptions import (
    InvalidNewOwnerError,
    ProjectNameAlreadyExistsError,
    ProjectNotFoundError,
    ProjectPermissionDeniedError,
)

PROJECT_ID = uuid7()
PROJECT_NAME = "Sitio web corporativo"
NOW = datetime(2026, 11, 1, tzinfo=UTC)
OWNER_ID, ADMIN_ID, MEMBER_ID, VIEWER_ID = (uuid7() for _ in range(4))
DEACTIVATED_ID, FORMER_ID, OUTSIDER_ID = uuid7(), uuid7(), uuid7()

USERNAMES = {
    OWNER_ID: "ana_lopez",
    ADMIN_ID: "carlos_rojas",
    MEMBER_ID: "dana_01",
    VIEWER_ID: "luis_observador",
    DEACTIVATED_ID: "sofia_inactiva",
    FORMER_ID: "mario_retirado",
    OUTSIDER_ID: "nadia_externa",
}
MEMBERSHIP_SPECS = {
    OWNER_ID: (ProjectRole.OWNER, None),
    ADMIN_ID: (ProjectRole.ADMIN, None),
    MEMBER_ID: (ProjectRole.MEMBER, None),
    VIEWER_ID: (ProjectRole.VIEWER, None),
    DEACTIVATED_ID: (ProjectRole.MEMBER, None),
    FORMER_ID: (ProjectRole.MEMBER, NOW),
}
INVALID_TARGETS = [
    "ana_lopez",
    "sofia_inactiva",
    "mario_retirado",
    "nadia_externa",
    "usuario_inexistente",
]


class FakeProjectRepository:
    def __init__(self, project, members, taken_names):
        self.project = project
        self.members = members
        self.taken_names = taken_names
        self.locked = []
        self.owner_changes = []

    def lock(self, project_id):
        self.locked.append(project_id)

    def get_by_id_and_member(self, project_id, user_id):
        member = self.members.get(user_id)
        if project_id != self.project.id or member is None or member.left_at is not None:
            return None
        return SimpleNamespace(project=self.project, role=member.role)

    def name_exists(self, owner_id, name, exclude_project_id=None):
        return (owner_id, name) in self.taken_names

    def change_owner(self, project_id, owner_id):
        self.owner_changes.append((project_id, owner_id))
        return self.project


class FakeMemberRepository:
    def __init__(self, members):
        self.members = members

    def get_by_project_and_user(self, project_id, user_id):
        return self.members.get(user_id) if project_id == PROJECT_ID else None

    def update(self, member):
        self.members[member.user_id] = member
        return member


class FakeAccountRepository:
    def __init__(self):
        self.accounts = {
            username: SimpleNamespace(
                user_id=user_id,
                username=username,
                status=(
                    AccountStatus.DEACTIVATED if user_id == DEACTIVATED_ID else AccountStatus.ACTIVE
                ),
            )
            for user_id, username in USERNAMES.items()
        }

    def get_by_username(self, username):
        return self.accounts.get(username)


class FakeUnitOfWork:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1


def make_world(taken_names=()):
    project = Project(id=PROJECT_ID, owner_id=OWNER_ID, name=PROJECT_NAME)
    members = {
        user_id: ProjectMember(
            id=uuid7(),
            project_id=PROJECT_ID,
            user_id=user_id,
            role=role,
            joined_at=NOW,
            left_at=left_at,
        )
        for user_id, (role, left_at) in MEMBERSHIP_SPECS.items()
    }
    projects = FakeProjectRepository(project, members, set(taken_names))
    unit_work = FakeUnitOfWork()
    service = TransferOwnershipService(
        projects, FakeMemberRepository(members), FakeAccountRepository(), unit_work
    )
    return SimpleNamespace(
        service=service, project=project, members=members, projects=projects, unit_work=unit_work
    )


def transfer(world, actor_id, username):
    return world.service.transfer(project_id=PROJECT_ID, actor_id=actor_id, username=username)


def assert_sin_cambios(world):
    assert world.project.owner_id == OWNER_ID
    assert world.members[OWNER_ID].role == ProjectRole.OWNER
    assert world.projects.owner_changes == []
    assert world.unit_work.commits == 0


# RF-PROJ-08-CA-01,02
@pytest.mark.parametrize("username", ["carlos_rojas", "dana_01", "luis_observador"])
def test_transferir_propiedad_a_un_miembro_activo(username):
    world = make_world()
    target_id = next(uid for uid, name in USERNAMES.items() if name == username)

    result = transfer(world, OWNER_ID, username)

    assert result.username == username
    assert result.member.role == ProjectRole.OWNER
    assert world.members[target_id].role == ProjectRole.OWNER
    assert world.members[OWNER_ID].role == ProjectRole.ADMIN
    assert world.project.owner_id == target_id
    assert world.projects.owner_changes == [(PROJECT_ID, target_id)]
    assert world.unit_work.commits == 1


# RF-PROJ-08-CA-05
def test_bloquear_el_proyecto_al_transferir():
    world = make_world()

    transfer(world, OWNER_ID, "dana_01")

    assert world.projects.locked == [PROJECT_ID]


# RF-PROJ-08-CA-01
@pytest.mark.parametrize("username", INVALID_TARGETS)
def test_rechazar_destino_invalido(username):
    world = make_world()

    with pytest.raises(InvalidNewOwnerError):
        transfer(world, OWNER_ID, username)

    assert_sin_cambios(world)


# RF-PROJ-08-CA-03
def test_rechazar_si_el_destino_ya_tiene_un_proyecto_con_ese_nombre():
    world = make_world(taken_names=[(MEMBER_ID, PROJECT_NAME)])

    with pytest.raises(ProjectNameAlreadyExistsError):
        transfer(world, OWNER_ID, "dana_01")

    assert_sin_cambios(world)
    assert world.members[MEMBER_ID].role == ProjectRole.MEMBER


# RF-PROJ-08
@pytest.mark.parametrize("actor_id", [ADMIN_ID, MEMBER_ID, VIEWER_ID])
def test_rechazar_a_quien_no_es_propietario(actor_id):
    world = make_world()

    with pytest.raises(ProjectPermissionDeniedError):
        transfer(world, actor_id, "dana_01")

    assert_sin_cambios(world)


# RF-PROJ-08
def test_validar_permiso_antes_que_el_destino():
    world = make_world()

    with pytest.raises(ProjectPermissionDeniedError):
        transfer(world, ADMIN_ID, "usuario_inexistente")


# RF-PROJ-08
def test_rechazar_usuario_que_no_es_miembro():
    world = make_world()

    with pytest.raises(ProjectNotFoundError):
        transfer(world, OUTSIDER_ID, "dana_01")

    assert_sin_cambios(world)
