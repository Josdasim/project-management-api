from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.projects.application.services.remove_member import RemoveMemberService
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


class FakeMemberTaskUnassigner:
    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def unassign_member_tasks(self, project_id, user_id):
        if self.fail:
            raise RuntimeError("fallo al desasignar")
        self.calls.append((project_id, user_id))


class FakeUnitOfWork:
    def __init__(self):
        self.commits = 0
        self.rollbacks = 0

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def make_world(fail_unassign=False):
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
    tasks = FakeMemberTaskUnassigner(fail=fail_unassign)
    unit_work = FakeUnitOfWork()
    service = RemoveMemberService(
        FakeProjectRepository(members),
        FakeMemberRepository(members),
        FakeAccountRepository(),
        tasks,
        unit_work,
    )
    return SimpleNamespace(service=service, members=members, tasks=tasks, unit_work=unit_work)


def active_ids(world):
    return {user_id for user_id, member in world.members.items() if member.left_at is None}


def remove(world, actor_id, username):
    return world.service.remove(project_id=PROJECT_ID, actor_id=actor_id, username=username)


def assert_sin_cambios(world, before):
    assert active_ids(world) == before
    assert world.tasks.calls == []
    assert world.unit_work.commits == 0


# RF-MEM-04-CA-01
@pytest.mark.parametrize("username", ["carlos_rojas", "dana_01", "luis_observador"])
def test_permitir_al_propietario_retirar_a_cualquier_miembro(username):
    world = make_world()
    before = active_ids(world)
    target_id = next(uid for uid, name in USERNAMES.items() if name == username)

    remove(world, OWNER_ID, username)

    assert world.members[target_id].left_at is not None
    assert active_ids(world) == before - {target_id}
    assert world.unit_work.commits == 1


# RF-MEM-04-CA-01
@pytest.mark.parametrize("username", ["dana_01", "luis_observador"])
def test_permitir_al_administrador_retirar_miembros_y_observadores(username):
    world = make_world()
    target_id = next(uid for uid, name in USERNAMES.items() if name == username)

    remove(world, ADMIN_ID, username)

    assert world.members[target_id].left_at is not None
    assert world.unit_work.commits == 1


# RF-MEM-04-CA-01
def test_rechazar_que_el_administrador_retire_a_otro_administrador():
    world = make_world()
    before = active_ids(world)

    with pytest.raises(ProjectPermissionDeniedError):
        remove(world, ADMIN_ID, "laura_admin")

    assert_sin_cambios(world, before)


# RF-MEM-04-CA-01
@pytest.mark.parametrize("actor_id", [OWNER_ID, ADMIN_ID])
def test_rechazar_retirar_al_propietario(actor_id):
    world = make_world()
    before = active_ids(world)

    with pytest.raises(ProjectPermissionDeniedError):
        remove(world, actor_id, "ana_lopez")

    assert_sin_cambios(world, before)


# RF-MEM-04-CA-02
def test_desasignar_las_tareas_del_miembro_retirado():
    world = make_world()

    remove(world, OWNER_ID, "dana_01")

    assert world.tasks.calls == [(PROJECT_ID, MEMBER_ID)]


# RF-MEM-04-CA-03
def test_no_confirmar_si_falla_la_desasignacion():
    world = make_world(fail_unassign=True)

    with pytest.raises(RuntimeError):
        remove(world, OWNER_ID, "dana_01")

    assert world.unit_work.commits == 0
    assert world.unit_work.rollbacks == 1


# RF-MEM-04
@pytest.mark.parametrize("actor_id", [MEMBER_ID, VIEWER_ID])
def test_rechazar_a_miembros_y_observadores(actor_id):
    world = make_world()
    before = active_ids(world)

    with pytest.raises(ProjectPermissionDeniedError):
        remove(world, actor_id, "luis_observador")

    assert_sin_cambios(world, before)


# RF-MEM-04
def test_validar_permiso_antes_que_el_destino():
    world = make_world()

    with pytest.raises(ProjectPermissionDeniedError):
        remove(world, MEMBER_ID, "usuario_inexistente")


# RF-MEM-04
@pytest.mark.parametrize("username", ["usuario_inexistente", "mario_retirado", "nadia_externa"])
def test_rechazar_destino_que_no_es_miembro_activo(username):
    world = make_world()
    before = active_ids(world)

    with pytest.raises(MemberNotFoundError):
        remove(world, OWNER_ID, username)

    assert_sin_cambios(world, before)


# RF-MEM-04
def test_rechazar_usuario_que_no_es_miembro():
    world = make_world()
    before = active_ids(world)

    with pytest.raises(ProjectNotFoundError):
        remove(world, OUTSIDER_ID, "dana_01")

    assert_sin_cambios(world, before)
