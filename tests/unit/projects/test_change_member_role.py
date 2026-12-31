from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.projects.application.services.change_member_role import (
    ChangeMemberRoleService,
)
from src.modules.projects.domain.entities import ProjectMember
from src.modules.projects.domain.enums import ProjectRole
from src.modules.projects.domain.exceptions import (
    MemberNotFoundError,
    ProjectNotFoundError,
    ProjectPermissionDeniedError,
)

PROJECT_ID = uuid7()
NOW = datetime(2026, 11, 1, tzinfo=UTC)
OWNER_ID, ADMIN_ID, OTHER_ADMIN_ID, MEMBER_ID, VIEWER_ID = (uuid7() for _ in range(5))
FORMER_ID, OUTSIDER_ID = uuid7(), uuid7()

USERNAMES = {
    OWNER_ID: "ana_lopez",
    ADMIN_ID: "carlos_rojas",
    OTHER_ADMIN_ID: "laura_admin",
    MEMBER_ID: "dana_01",
    VIEWER_ID: "luis_observador",
    FORMER_ID: "mario_retirado",
    OUTSIDER_ID: "nadia_externa",
}
MEMBERSHIP_SPECS = {
    OWNER_ID: (ProjectRole.OWNER, None),
    ADMIN_ID: (ProjectRole.ADMIN, None),
    OTHER_ADMIN_ID: (ProjectRole.ADMIN, None),
    MEMBER_ID: (ProjectRole.MEMBER, None),
    VIEWER_ID: (ProjectRole.VIEWER, None),
    FORMER_ID: (ProjectRole.MEMBER, NOW),
}


class FakeProjectRepository:
    def __init__(self, members):
        self.members = members

    def get_by_id_and_member(self, project_id, user_id):
        member = self.members.get(user_id)
        if project_id != PROJECT_ID or member is None or member.left_at is not None:
            return None
        return SimpleNamespace(role=member.role)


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
            username: SimpleNamespace(user_id=user_id, username=username)
            for user_id, username in USERNAMES.items()
        }

    def get_by_username(self, username):
        return self.accounts.get(username)


class FakeUnitOfWork:
    def __init__(self):
        self.commits = 0
        self.rollbacks = 0

    def commit(self):
        self.commits += 1
        
    def rollback(self):
        self.rollbacks += 1


def make_world():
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
    unit_work = FakeUnitOfWork()
    service = ChangeMemberRoleService(
        FakeProjectRepository(members),
        FakeMemberRepository(members),
        FakeAccountRepository(),
        unit_work,
    )
    return SimpleNamespace(service=service, members=members, unit_work=unit_work)


def roles(world):
    return {user_id: member.role for user_id, member in world.members.items()}


def change_role(world, actor_id, username, role):
    return world.service.change_role(
        project_id=PROJECT_ID, actor_id=actor_id, username=username, role=role
    )


def assert_sin_cambios(world, before):
    assert roles(world) == before
    assert world.unit_work.commits == 0


# RF-MEM-03-CA-01
@pytest.mark.parametrize("actor_id", [OWNER_ID, ADMIN_ID])
@pytest.mark.parametrize(
    "username, new_role",
    [("dana_01", ProjectRole.VIEWER), ("luis_observador", ProjectRole.MEMBER)],
)
def test_permitir_cambiar_entre_miembro_y_observador(actor_id, username, new_role):
    world = make_world()

    result = change_role(world, actor_id, username, new_role)

    assert result.username == username
    assert result.member.role == new_role
    assert world.unit_work.commits == 1


# RF-MEM-03-CA-02
def test_permitir_al_propietario_promover_a_administrador():
    world = make_world()

    result = change_role(world, OWNER_ID, "dana_01", ProjectRole.ADMIN)

    assert result.member.role == ProjectRole.ADMIN
    assert world.members[MEMBER_ID].role == ProjectRole.ADMIN


# RF-MEM-03-CA-02
def test_permitir_al_propietario_degradar_a_un_administrador():
    world = make_world()

    result = change_role(world, OWNER_ID, "carlos_rojas", ProjectRole.MEMBER)

    assert result.member.role == ProjectRole.MEMBER
    assert world.members[ADMIN_ID].role == ProjectRole.MEMBER


# RF-MEM-03-CA-02
def test_rechazar_que_el_administrador_promueva_a_administrador():
    world = make_world()
    before = roles(world)

    with pytest.raises(ProjectPermissionDeniedError):
        change_role(world, ADMIN_ID, "dana_01", ProjectRole.ADMIN)

    assert_sin_cambios(world, before)


# RF-MEM-03-CA-03
def test_rechazar_que_el_administrador_modifique_a_otro_administrador():
    world = make_world()
    before = roles(world)

    with pytest.raises(ProjectPermissionDeniedError):
        change_role(world, ADMIN_ID, "laura_admin", ProjectRole.MEMBER)

    assert_sin_cambios(world, before)


# RF-MEM-03-CA-03
def test_rechazar_que_el_administrador_modifique_su_propio_rol():
    world = make_world()
    before = roles(world)

    with pytest.raises(ProjectPermissionDeniedError):
        change_role(world, ADMIN_ID, "carlos_rojas", ProjectRole.MEMBER)

    assert_sin_cambios(world, before)


# RF-MEM-03-CA-04
@pytest.mark.parametrize("actor_id", [OWNER_ID, ADMIN_ID])
def test_rechazar_cambiar_el_rol_del_propietario(actor_id):
    world = make_world()
    before = roles(world)

    with pytest.raises(ProjectPermissionDeniedError):
        change_role(world, actor_id, "ana_lopez", ProjectRole.MEMBER)

    assert_sin_cambios(world, before)


# RF-MEM-03
@pytest.mark.parametrize("actor_id", [MEMBER_ID, VIEWER_ID])
def test_rechazar_a_miembros_y_observadores(actor_id):
    world = make_world()
    before = roles(world)

    with pytest.raises(ProjectPermissionDeniedError):
        change_role(world, actor_id, "dana_01", ProjectRole.VIEWER)

    assert_sin_cambios(world, before)


# RF-MEM-03
def test_validar_permiso_antes_que_el_destino():
    world = make_world()

    with pytest.raises(ProjectPermissionDeniedError):
        change_role(world, MEMBER_ID, "usuario_inexistente", ProjectRole.VIEWER)


# RF-MEM-03
@pytest.mark.parametrize("username", ["usuario_inexistente", "mario_retirado", "nadia_externa"])
def test_rechazar_destino_que_no_es_miembro_activo(username):
    world = make_world()
    before = roles(world)

    with pytest.raises(MemberNotFoundError):
        change_role(world, OWNER_ID, username, ProjectRole.VIEWER)

    assert_sin_cambios(world, before)


# RF-MEM-03
def test_rechazar_usuario_que_no_es_miembro():
    world = make_world()
    before = roles(world)

    with pytest.raises(ProjectNotFoundError):
        change_role(world, OUTSIDER_ID, "dana_01", ProjectRole.VIEWER)

    assert_sin_cambios(world, before)
