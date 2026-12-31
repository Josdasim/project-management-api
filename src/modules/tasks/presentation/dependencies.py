from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from src.core.database import get_db
from src.modules.auth.public_dependencies import SqlAlchemyAccountRepository
from src.modules.projects.public_dependencies import (
    SqlAlchemyProjectMemberRepository,
    SqlAlchemyProjectRepository,
)
from src.modules.tasks.application.services.assign_task import AssignTaskService
from src.modules.tasks.application.services.change_task_status import ChangeTaskStatusService
from src.modules.tasks.application.services.create_task import CreateTaskService
from src.modules.tasks.application.services.delete_task import DeleteTaskService
from src.modules.tasks.application.services.get_task import GetTaskService
from src.modules.tasks.application.services.list_tasks import ListTasksService
from src.modules.tasks.application.services.update_task import UpdateTaskService
from src.modules.tasks.infrastructure.repositories.task_repository import SqlAlchemyTaskRepository


def get_create_task_service(db: Annotated[Session, Depends(get_db)]) -> CreateTaskService:
    return CreateTaskService(
        task=SqlAlchemyTaskRepository(db),
        project=SqlAlchemyProjectRepository(db),
        member=SqlAlchemyProjectMemberRepository(db),
        account=SqlAlchemyAccountRepository(db),
        unit_work=db,
    )


def get_task_service(db: Annotated[Session, Depends(get_db)]) -> GetTaskService:
    return GetTaskService(
        task=SqlAlchemyTaskRepository(db),
        project=SqlAlchemyProjectRepository(db),
        account=SqlAlchemyAccountRepository(db),
    )


def get_list_tasks_service(db: Annotated[Session, Depends(get_db)]) -> ListTasksService:
    return ListTasksService(
        task=SqlAlchemyTaskRepository(db),
        project=SqlAlchemyProjectRepository(db),
        account=SqlAlchemyAccountRepository(db),
    )


def get_change_task_status_service(
    db: Annotated[Session, Depends(get_db)],
) -> ChangeTaskStatusService:
    return ChangeTaskStatusService(
        task=SqlAlchemyTaskRepository(db),
        project=SqlAlchemyProjectRepository(db),
        account=SqlAlchemyAccountRepository(db),
        unit_work=db,
    )


def get_update_task_service(db: Annotated[Session, Depends(get_db)]) -> UpdateTaskService:
    return UpdateTaskService(
        task=SqlAlchemyTaskRepository(db),
        project=SqlAlchemyProjectRepository(db),
        account=SqlAlchemyAccountRepository(db),
        unit_work=db,
    )


def get_assign_task_service(db: Annotated[Session, Depends(get_db)]) -> AssignTaskService:
    return AssignTaskService(
        task=SqlAlchemyTaskRepository(db),
        project=SqlAlchemyProjectRepository(db),
        member=SqlAlchemyProjectMemberRepository(db),
        account=SqlAlchemyAccountRepository(db),
        unit_work=db,
    )


def get_delete_task_service(db: Annotated[Session, Depends(get_db)]) -> DeleteTaskService:
    return DeleteTaskService(
        task=SqlAlchemyTaskRepository(db),
        project=SqlAlchemyProjectRepository(db),
        unit_work=db,
    )
