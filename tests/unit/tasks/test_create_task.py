from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.auth.public import AccountStatus
from src.modules.projects.public import ProjectNotFoundError, ProjectRole
from src.modules.tasks.application.services.create_task import CreateTaskService
from src.modules.tasks.domain.enums import TaskPriority, TaskStatus
from src.modules.tasks.domain.exceptions import InvalidAssigneeError, TaskPermissionDeniedError

PROJECT_ID = uuid7()
OWNER_ID, ADMIN_ID, MEMBER_ID, OTHER_MEMBER_ID, VIEWER_ID = (uuid7() for _ in range(5))
DEACTIVATED_ID, FORMER_ID, OUTSIDER_ID = uuid7(), uuid7(), uuid7()

USERNAMES = {
    OWNER_ID: "ana_lopez",
    ADMIN_ID: "carlos_rojas",
    MEMBER_ID: "dana_01",
    OTHER_MEMBER_ID: "pedro_gomez",
    VIEWER_ID: "luis_observador",
    DEACTIVATED_ID: "sofia_inactiva",
    FORMER_ID: "mario_retirado",
    OUTSIDER_ID: "nadia_externa",
}
MEMBERSHIPS = {
    OWNER_ID: SimpleNamespace(role=ProjectRole.OWNER, left_at=None),
    ADMIN_ID: SimpleNamespace(role=ProjectRole.ADMIN, left_at=None),
    MEMBER_ID: SimpleNamespace(role=ProjectRole.MEMBER, left_at=None),
    OTHER_MEMBER_ID: SimpleNamespace(role=ProjectRole.MEMBER, left_at=None),
    VIEWER_ID: SimpleNamespace(role=ProjectRole.VIEWER, left_at=None),
    DEACTIVATED_ID: SimpleNamespace(role=ProjectRole.MEMBER, left_at=None),
    FORMER_ID: SimpleNamespace(role=ProjectRole.MEMBER, left_at="2026-11-01"),
}
INVALID_ASSIGNEES = [
    "luis_observador",
    "mario_retirado",
    "sofia_inactiva",
    "nadia_externa",
    "usuario_inexistente",
]
TITLE = "Diseñar la página de inicio"


class FakeTaskRepository:
    def __init__(self):
        self.tasks = {}

    def add(self, task):
        self.tasks[task.id] = task
        return task


class FakeProjectRepository:
    def get_by_id_and_member(self, project_id, user_id):
        membership = MEMBERSHIPS.get(user_id)
        if project_id != PROJECT_ID or membership is None or membership.left_at is not None:
            return None
        return SimpleNamespace(role=membership.role)


class FakeMemberRepository:
    def get_by_project_and_user(self, project_id, user_id):
        return MEMBERSHIPS.get(user_id) if project_id == PROJECT_ID else None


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

    def list_by_user_ids(self, user_ids):
        return [a for a in self.accounts.values() if a.user_id in user_ids]


class FakeUnitOfWork:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1


def make_service():
    tasks = FakeTaskRepository()
    unit_work = FakeUnitOfWork()
    service = CreateTaskService(
        tasks,
        FakeProjectRepository(),
        FakeMemberRepository(),
        FakeAccountRepository(),
        unit_work,
    )
    return service, tasks, unit_work


def create(service, actor_id, **fields):
    fields.setdefault("title", TITLE)
    return service.create(project_id=PROJECT_ID, actor_id=actor_id, **fields)


# RF-TASK-01-CA-01,02,04
@pytest.mark.parametrize("actor_id", [OWNER_ID, ADMIN_ID, MEMBER_ID])
def test_crear_tarea_con_solo_el_titulo(actor_id):
    service, tasks, unit_work = make_service()

    detail = create(service, actor_id)

    assert detail.task.title == TITLE
    assert detail.task.status == TaskStatus.PENDING
    assert detail.task.priority == TaskPriority.LOW
    assert detail.task.assigned_to is None
    assert detail.task.created_by == actor_id
    assert detail.created_by_username == USERNAMES[actor_id]
    assert detail.assigned_to_username is None
    assert detail.task.id in tasks.tasks
    assert unit_work.commits == 1


# RF-TASK-01-CA-01
def test_crear_tarea_con_descripcion_y_prioridad():
    service, _, _ = make_service()

    detail = create(
        service, OWNER_ID, description="Maquetar el inicio", priority=TaskPriority.URGENT
    )

    assert detail.task.description == "Maquetar el inicio"
    assert detail.task.priority == TaskPriority.URGENT


# RF-TASK-01-CA-01
def test_quitar_los_espacios_del_titulo():
    service, _, _ = make_service()

    detail = create(service, OWNER_ID, title="  Diseñar la página de inicio  ")

    assert detail.task.title == TITLE


# RF-TASK-01-CA-05
def test_rechazar_observador():
    service, tasks, unit_work = make_service()

    with pytest.raises(TaskPermissionDeniedError):
        create(service, VIEWER_ID)

    assert tasks.tasks == {}
    assert unit_work.commits == 0


# RF-TASK-01-CA-03
@pytest.mark.parametrize("actor_id", [OWNER_ID, ADMIN_ID])
def test_permitir_a_gestores_asignar_un_responsable(actor_id):
    service, _, _ = make_service()

    detail = create(service, actor_id, assigned_to="dana_01")

    assert detail.task.assigned_to == MEMBER_ID
    assert detail.assigned_to_username == "dana_01"
    assert detail.created_by_username == USERNAMES[actor_id]


# RF-TASK-01-CA-03
def test_permitir_al_miembro_asignarse_a_si_mismo():
    service, _, _ = make_service()

    detail = create(service, MEMBER_ID, assigned_to="dana_01")

    assert detail.task.assigned_to == MEMBER_ID
    assert detail.assigned_to_username == "dana_01"


# RF-TASK-01-CA-03
@pytest.mark.parametrize("assigned_to", ["pedro_gomez", "luis_observador", "usuario_inexistente"])
def test_rechazar_miembro_que_asigna_a_otro_usuario(assigned_to):
    service, tasks, unit_work = make_service()

    with pytest.raises(TaskPermissionDeniedError):
        create(service, MEMBER_ID, assigned_to=assigned_to)

    assert tasks.tasks == {}
    assert unit_work.commits == 0


# RF-TASK-01-CA-03
@pytest.mark.parametrize("assigned_to", INVALID_ASSIGNEES)
def test_rechazar_responsable_invalido(assigned_to):
    service, tasks, unit_work = make_service()

    with pytest.raises(InvalidAssigneeError):
        create(service, OWNER_ID, assigned_to=assigned_to)

    assert tasks.tasks == {}
    assert unit_work.commits == 0


# RF-TASK-01-CA-05
def test_rechazar_usuario_que_no_es_miembro():
    service, tasks, unit_work = make_service()

    with pytest.raises(ProjectNotFoundError):
        create(service, OUTSIDER_ID)

    assert tasks.tasks == {}
    assert unit_work.commits == 0
