from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.auth.public import AccountStatus
from src.modules.projects.public import ProjectNotFoundError, ProjectRole
from src.modules.tasks.application.services.assign_task import AssignTaskService
from src.modules.tasks.domain.entities import Task
from src.modules.tasks.domain.enums import TaskStatus
from src.modules.tasks.domain.exceptions import (
    InvalidAssigneeError,
    TaskNotEditableError,
    TaskNotFoundError,
    TaskPermissionDeniedError,
)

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


class FakeTaskRepository:
    def __init__(self, task):
        self.tasks = {task.id: task}

    def get_by_id_and_project(self, task_id, project_id):
        task = self.tasks.get(task_id)
        return task if task and task.project_id == project_id else None

    def update(self, task):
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
        self.rollbacks = 0

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def make_task(status=TaskStatus.PENDING, assigned_to=None):
    return Task(
        id=uuid7(),
        project_id=PROJECT_ID,
        title="Diseñar la página de inicio",
        created_by=OWNER_ID,
        status=status,
        assigned_to=assigned_to,
    )


def make_service(task):
    unit_work = FakeUnitOfWork()
    service = AssignTaskService(
        FakeTaskRepository(task),
        FakeProjectRepository(),
        FakeMemberRepository(),
        FakeAccountRepository(),
        unit_work,
    )
    return service, unit_work


def assign(service, task, actor_id, assigned_to):
    return service.assign(
        project_id=PROJECT_ID, task_id=task.id, actor_id=actor_id, assigned_to=assigned_to
    )


# RF-TASK-05-CA-01
@pytest.mark.parametrize("actor_id", [OWNER_ID, ADMIN_ID])
def test_permitir_a_gestores_asignar_un_responsable(actor_id):
    task = make_task()
    service, unit_work = make_service(task)

    detail = assign(service, task, actor_id, "dana_01")

    assert detail.task.assigned_to == MEMBER_ID
    assert detail.assigned_to_username == "dana_01"
    assert unit_work.commits == 1


# RF-TASK-05-CA-01
def test_permitir_reasignar_dejando_un_solo_responsable():
    task = make_task(assigned_to=MEMBER_ID)
    service, _ = make_service(task)

    detail = assign(service, task, OWNER_ID, "pedro_gomez")

    assert detail.task.assigned_to == OTHER_MEMBER_ID
    assert detail.assigned_to_username == "pedro_gomez"


# RF-TASK-05-CA-01
@pytest.mark.parametrize("actor_id", [OWNER_ID, ADMIN_ID])
def test_permitir_a_gestores_desasignar(actor_id):
    task = make_task(assigned_to=MEMBER_ID)
    service, unit_work = make_service(task)

    detail = assign(service, task, actor_id, None)

    assert detail.task.assigned_to is None
    assert detail.assigned_to_username is None
    assert unit_work.commits == 1


# RF-TASK-05-CA-02
def test_permitir_al_miembro_asignarse_una_tarea_sin_responsable():
    task = make_task()
    service, _ = make_service(task)

    detail = assign(service, task, MEMBER_ID, "dana_01")

    assert detail.task.assigned_to == MEMBER_ID


# RF-TASK-05-CA-02
def test_permitir_al_miembro_desasignarse_de_su_tarea():
    task = make_task(assigned_to=MEMBER_ID)
    service, _ = make_service(task)

    detail = assign(service, task, MEMBER_ID, None)

    assert detail.task.assigned_to is None


# RF-TASK-05-CA-02
def test_rechazar_miembro_que_se_asigna_una_tarea_con_otro_responsable():
    task = make_task(assigned_to=OTHER_MEMBER_ID)
    service, unit_work = make_service(task)

    with pytest.raises(TaskPermissionDeniedError):
        assign(service, task, MEMBER_ID, "dana_01")

    assert task.assigned_to == OTHER_MEMBER_ID
    assert unit_work.commits == 0


# RF-TASK-05-CA-02
def test_rechazar_miembro_que_desasigna_a_otro_usuario():
    task = make_task(assigned_to=OTHER_MEMBER_ID)
    service, unit_work = make_service(task)

    with pytest.raises(TaskPermissionDeniedError):
        assign(service, task, MEMBER_ID, None)

    assert task.assigned_to == OTHER_MEMBER_ID
    assert unit_work.commits == 0


# RF-TASK-05-CA-02
@pytest.mark.parametrize("assigned_to", ["pedro_gomez", "luis_observador", "usuario_inexistente"])
def test_validar_permiso_antes_que_el_responsable(assigned_to):
    task = make_task()
    service, unit_work = make_service(task)

    with pytest.raises(TaskPermissionDeniedError):
        assign(service, task, MEMBER_ID, assigned_to)

    assert unit_work.commits == 0


# RF-TASK-05-CA-05
@pytest.mark.parametrize("assigned_to", [None, "dana_01"])
def test_rechazar_observador(assigned_to):
    task = make_task(assigned_to=MEMBER_ID)
    service, unit_work = make_service(task)

    with pytest.raises(TaskPermissionDeniedError):
        assign(service, task, VIEWER_ID, assigned_to)

    assert unit_work.commits == 0


# RF-TASK-05-CA-03
@pytest.mark.parametrize("assigned_to", INVALID_ASSIGNEES)
def test_rechazar_responsable_invalido(assigned_to):
    task = make_task()
    service, unit_work = make_service(task)

    with pytest.raises(InvalidAssigneeError):
        assign(service, task, OWNER_ID, assigned_to)

    assert task.assigned_to is None
    assert unit_work.commits == 0


# RF-TASK-05-CA-06
@pytest.mark.parametrize("status", [TaskStatus.COMPLETED, TaskStatus.CANCELLED])
@pytest.mark.parametrize("assigned_to", ["pedro_gomez", None])
def test_rechazar_tarea_completada_o_cancelada(status, assigned_to):
    task = make_task(status=status, assigned_to=MEMBER_ID)
    service, unit_work = make_service(task)

    with pytest.raises(TaskNotEditableError):
        assign(service, task, OWNER_ID, assigned_to)

    assert task.assigned_to == MEMBER_ID
    assert unit_work.commits == 0


# RF-TASK-05-CA-05,06
@pytest.mark.parametrize("actor_id", [MEMBER_ID, VIEWER_ID])
def test_validar_permiso_antes_que_el_estado(actor_id):
    task = make_task(status=TaskStatus.COMPLETED, assigned_to=OTHER_MEMBER_ID)
    service, _ = make_service(task)

    with pytest.raises(TaskPermissionDeniedError):
        assign(service, task, actor_id, "dana_01")


# RF-TASK-05-CA-01
def test_rechazar_usuario_que_no_es_miembro():
    task = make_task()
    service, _ = make_service(task)

    with pytest.raises(ProjectNotFoundError):
        assign(service, task, OUTSIDER_ID, "dana_01")


# RF-TASK-05-CA-01
def test_rechazar_tarea_inexistente():
    service, _ = make_service(make_task())

    with pytest.raises(TaskNotFoundError):
        assign(service, make_task(), OWNER_ID, "dana_01")
