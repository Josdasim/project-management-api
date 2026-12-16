from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.users.application.services.update_profile import UpdateProfileService
from src.modules.users.domain.entities import User
from src.modules.users.domain.exceptions import UserNotFoundError

DANA_ID, PEDRO_ID = uuid7(), uuid7()


class FakeUserRepository:
    def __init__(self):
        self.users = {
            DANA_ID: User(id=DANA_ID, first_name="Dana", last_name="López"),
            PEDRO_ID: User(id=PEDRO_ID, first_name="Pedro", last_name="Gómez"),
        }

    def get_by_id(self, user_id):
        return self.users.get(user_id)

    def update(self, user):
        self.users[user.id] = user
        return user


class FakeUnitOfWork:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1


def make_world():
    users = FakeUserRepository()
    unit_work = FakeUnitOfWork()
    service = UpdateProfileService(users, unit_work)
    return SimpleNamespace(service=service, users=users, unit_work=unit_work)


def names(world, user_id):
    user = world.users.users[user_id]
    return user.first_name, user.last_name


# RF-USER-02-CA-01
def test_actualizar_el_nombre():
    world = make_world()

    updated = world.service.update(DANA_ID, {"first_name": "Daniela"})

    assert updated.first_name == "Daniela"
    assert names(world, DANA_ID) == ("Daniela", "López")
    assert world.unit_work.commits == 1


# RF-USER-02-CA-04
def test_conservar_el_nombre_si_solo_se_envia_el_apellido():
    world = make_world()

    updated = world.service.update(DANA_ID, {"last_name": "Pérez"})

    assert updated.last_name == "Pérez"
    assert names(world, DANA_ID) == ("Dana", "Pérez")


# RF-USER-02-CA-01
def test_actualizar_nombre_y_apellido():
    world = make_world()

    world.service.update(DANA_ID, {"first_name": "Daniela", "last_name": "Pérez"})

    assert names(world, DANA_ID) == ("Daniela", "Pérez")


# RF-USER-02-CA-05
def test_eliminar_el_apellido_con_null():
    world = make_world()

    updated = world.service.update(DANA_ID, {"last_name": None})

    assert updated.last_name is None
    assert names(world, DANA_ID) == ("Dana", None)


# RF-USER-02-CA-04
def test_conservar_los_datos_si_no_se_envian_campos():
    world = make_world()

    world.service.update(DANA_ID, {})

    assert names(world, DANA_ID) == ("Dana", "López")


# RF-USER-02-CA-02,03
def test_ignorar_los_campos_que_no_son_del_perfil():
    world = make_world()

    world.service.update(
        DANA_ID, {"id": str(PEDRO_ID), "username": "otro", "first_name": "Daniela"}
    )

    assert world.users.users[DANA_ID].id == DANA_ID
    assert not hasattr(world.users.users[DANA_ID], "username")
    assert names(world, DANA_ID) == ("Daniela", "López")


# RF-USER-02-CA-06
def test_modificar_solo_el_perfil_del_usuario_indicado():
    world = make_world()

    world.service.update(DANA_ID, {"first_name": "Daniela", "last_name": "Pérez"})

    assert names(world, PEDRO_ID) == ("Pedro", "Gómez")


# RF-USER-02
def test_rechazar_usuario_inexistente():
    world = make_world()

    with pytest.raises(UserNotFoundError):
        world.service.update(uuid7(), {"first_name": "Daniela"})

    assert world.unit_work.commits == 0
