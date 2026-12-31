from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.projects.public import ProjectNotFoundError, ProjectRole
from src.modules.tasks.application.services.change_task_status import ChangeTaskStatusService
from src.modules.tasks.domain.entities import Task
from src.modules.tasks.domain.enums import TaskStatus
from src.modules.tasks.domain.exceptions import (
    InvalidStatusTransitionError,
    TaskNotFoundError,
    TaskPermissionDeniedError,
)

PROJECT_ID = uuid7()
OWNER_ID, ADMIN_ID, MEMBER_ID, VIEWER_ID = uuid7(), uuid7(), uuid7(), uuid7()
USERNAMES = {
    OWNER_ID: "ana_lopez",
    ADMIN_ID: "carlos_rojas",
    MEMBER_ID: "dana_01",
    VIEWER_ID: "luis_observador",
}
ROLES = {
    OWNER_ID: ProjectRole.OWNER,
    ADMIN_ID: ProjectRole.ADMIN,
    MEMBER_ID: ProjectRole.MEMBER,
    VIEWER_ID: ProjectRole.VIEWER,
}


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
        if project_id != PROJECT_ID or user_id not in ROLES:
            return None
        return SimpleNamespace(role=ROLES[user_id])


class FakeAccountRepository:
    def list_by_user_ids(self, user_ids):
        return [SimpleNamespace(user_id=i, username=USERNAMES[i]) for i in user_ids]


class FakeUnitOfWork:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1


def make_task(status=TaskStatus.PENDING, assigned_to=None, created_by=OWNER_ID):
    return Task(
        id=uuid7(),
        project_id=PROJECT_ID,
        title="Diseñar la página de inicio",
        created_by=created_by,
        status=status,
        assigned_to=assigned_to,
    )


def make_service(task):
    unit_work = FakeUnitOfWork()
    service = ChangeTaskStatusService(
        FakeTaskRepository(task), FakeProjectRepository(), FakeAccountRepository(), unit_work
    )
    return service, unit_work


def change(service, task, actor_id, status):
    return service.change_status(
        project_id=PROJECT_ID, task_id=task.id, actor_id=actor_id, status=status
    )


# RF-TASK-06-CA-03
@pytest.mark.parametrize(
    "initial, new",
    [
        (TaskStatus.PENDING, TaskStatus.IN_PROGRESS),
        (TaskStatus.PENDING, TaskStatus.CANCELLED),
        (TaskStatus.IN_PROGRESS, TaskStatus.PENDING),
        (TaskStatus.IN_PROGRESS, TaskStatus.COMPLETED),
        (TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED),
        (TaskStatus.COMPLETED, TaskStatus.IN_PROGRESS),
        (TaskStatus.CANCELLED, TaskStatus.PENDING),
    ],
)
def test_permitir_transicion_valida(initial, new):
    task = make_task(status=initial)
    service, unit_work = make_service(task)

    detail = change(service, task, OWNER_ID, new)

    assert detail.task.status == new
    assert unit_work.commits == 1


# RF-TASK-06-CA-03
@pytest.mark.parametrize(
    "initial, new",
    [
        (TaskStatus.PENDING, TaskStatus.COMPLETED),
        (TaskStatus.COMPLETED, TaskStatus.PENDING),
        (TaskStatus.COMPLETED, TaskStatus.CANCELLED),
        (TaskStatus.CANCELLED, TaskStatus.IN_PROGRESS),
        (TaskStatus.CANCELLED, TaskStatus.COMPLETED),
        (TaskStatus.PENDING, TaskStatus.PENDING),
        (TaskStatus.IN_PROGRESS, TaskStatus.IN_PROGRESS),
        (TaskStatus.COMPLETED, TaskStatus.COMPLETED),
        (TaskStatus.CANCELLED, TaskStatus.CANCELLED),
    ],
)
def test_rechazar_transicion_invalida(initial, new):
    task = make_task(status=initial)
    service, unit_work = make_service(task)

    with pytest.raises(InvalidStatusTransitionError):
        change(service, task, OWNER_ID, new)

    assert task.status == initial
    assert unit_work.commits == 0


# RF-TASK-06-CA-02
@pytest.mark.parametrize("actor_id", [OWNER_ID, ADMIN_ID])
def test_permitir_a_gestores_cambiar_cualquier_tarea(actor_id):
    task = make_task(assigned_to=MEMBER_ID)
    service, _ = make_service(task)

    detail = change(service, task, actor_id, TaskStatus.IN_PROGRESS)

    assert detail.task.status == TaskStatus.IN_PROGRESS


# RF-TASK-06-CA-02
def test_permitir_al_miembro_cambiar_su_tarea_asignada():
    task = make_task(assigned_to=MEMBER_ID)
    service, _ = make_service(task)

    detail = change(service, task, MEMBER_ID, TaskStatus.IN_PROGRESS)

    assert detail.task.status == TaskStatus.IN_PROGRESS
    assert detail.assigned_to_username == "dana_01"


# RF-TASK-06-CA-02
def test_rechazar_miembro_no_asignado_aunque_sea_el_creador():
    task = make_task(created_by=MEMBER_ID)
    service, unit_work = make_service(task)

    with pytest.raises(TaskPermissionDeniedError):
        change(service, task, MEMBER_ID, TaskStatus.IN_PROGRESS)

    assert unit_work.commits == 0


# RF-TASK-06-CA-04
def test_rechazar_observador():
    task = make_task()
    service, unit_work = make_service(task)

    with pytest.raises(TaskPermissionDeniedError):
        change(service, task, VIEWER_ID, TaskStatus.IN_PROGRESS)

    assert unit_work.commits == 0


# RF-TASK-06-CA-02
@pytest.mark.parametrize("actor_id", [MEMBER_ID, VIEWER_ID])
def test_validar_permiso_antes_que_la_transicion(actor_id):
    task = make_task()
    service, _ = make_service(task)

    with pytest.raises(TaskPermissionDeniedError):
        change(service, task, actor_id, TaskStatus.COMPLETED)


# RF-TASK-06-CA-02
def test_rechazar_usuario_que_no_es_miembro():
    task = make_task()
    service, _ = make_service(task)

    with pytest.raises(ProjectNotFoundError):
        change(service, task, uuid7(), TaskStatus.IN_PROGRESS)


# RF-TASK-06-CA-02
def test_rechazar_tarea_inexistente():
    service, _ = make_service(make_task())

    with pytest.raises(TaskNotFoundError):
        change(service, make_task(), OWNER_ID, TaskStatus.IN_PROGRESS)
