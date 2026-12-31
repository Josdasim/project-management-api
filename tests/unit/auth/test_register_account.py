from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.auth.application.services.register_account import RegisterAccountService
from src.modules.auth.domain.entities import Account
from src.modules.auth.domain.enums import AccountStatus
from src.modules.auth.domain.exceptions import (
    EmailAlreadyExistsError,
    UsernameAlreadyExistsError,
)

PASSWORD = "passdedana01"
EXISTING = Account(
    id=uuid7(),
    user_id=uuid7(),
    username="dana_01",
    email="dana@correo.com",
    password_hash="hash::otra_clave",
)
NEW_USER = {
    "username": "pedro_gomez",
    "email": "pedro@correo.com",
    "password": PASSWORD,
    "first_name": "Pedro",
}


class FakeAccountRepository:
    def __init__(self, fail_add=False):
        self.fail_add = fail_add
        self.accounts = {EXISTING.id: EXISTING}

    def username_exists(self, username):
        return any(a.username == username for a in self.accounts.values())

    def email_exists(self, email):
        return any(a.email == email for a in self.accounts.values())

    def add(self, account):
        if self.fail_add:
            raise RuntimeError("fallo al crear la cuenta")
        self.accounts[account.id] = account
        return account


class FakeUserRepository:
    def __init__(self):
        self.users = {}

    def add(self, user):
        self.users[user.id] = user
        return user


class FakePasswordHasher:
    def __init__(self):
        self.hashed = []

    def hash(self, password):
        self.hashed.append(password)
        return f"hash::{password}"


class FakeUnitOfWork:
    def __init__(self):
        self.commits = 0
        self.rollbacks = 0

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def make_world(fail_add=False):
    accounts = FakeAccountRepository(fail_add=fail_add)
    users = FakeUserRepository()
    hasher = FakePasswordHasher()
    unit_work = FakeUnitOfWork()
    service = RegisterAccountService(accounts, users, hasher, unit_work)
    return SimpleNamespace(
        service=service, accounts=accounts, users=users, hasher=hasher, unit_work=unit_work
    )


def register(world, **overrides):
    return world.service.register(**{**NEW_USER, **overrides})


def assert_sin_registro(world):
    assert list(world.accounts.accounts) == [EXISTING.id]
    assert world.users.users == {}
    assert world.unit_work.commits == 0


# RF-AUTH-01-CA-01,04
def test_registrar_con_datos_validos():
    world = make_world()

    result = register(world)

    assert result.account.username == "pedro_gomez"
    assert result.account.email == "pedro@correo.com"
    assert result.account.status == AccountStatus.ACTIVE
    assert result.account.user_id == result.user.id
    assert result.user.first_name == "Pedro"
    assert result.user.last_name is None
    assert world.accounts.accounts[result.account.id] is result.account
    assert world.users.users[result.user.id] is result.user
    assert world.unit_work.commits == 1


# RF-AUTH-01-CA-01
def test_guardar_el_apellido_si_se_indica():
    world = make_world()

    result = register(world, last_name="Gómez")

    assert result.user.last_name == "Gómez"


# RF-AUTH-01-CA-02
def test_normalizar_el_username_y_el_correo():
    world = make_world()

    result = register(world, username="  Pedro_Gomez ", email=" PEDRO@Correo.com ")

    assert result.account.username == "pedro_gomez"
    assert result.account.email == "pedro@correo.com"


# RNF-SEC-01
def test_guardar_solo_el_hash_de_la_contrasena():
    world = make_world()

    result = register(world)

    assert world.hasher.hashed == [PASSWORD]
    assert result.account.password_hash == f"hash::{PASSWORD}"
    assert result.account.password_hash != PASSWORD


# RF-AUTH-01-CA-02
@pytest.mark.parametrize("username", ["dana_01", "DANA_01"])
def test_rechazar_username_repetido(username):
    world = make_world()

    with pytest.raises(UsernameAlreadyExistsError):
        register(world, username=username)

    assert_sin_registro(world)


# RF-AUTH-01-CA-02
@pytest.mark.parametrize("email", ["dana@correo.com", "DANA@Correo.com"])
def test_rechazar_correo_repetido(email):
    world = make_world()

    with pytest.raises(EmailAlreadyExistsError):
        register(world, email=email)

    assert_sin_registro(world)


# RF-AUTH-01-CA-02
def test_validar_el_username_antes_que_el_correo():
    world = make_world()

    with pytest.raises(UsernameAlreadyExistsError):
        register(world, username="dana_01", email="dana@correo.com")


# RF-AUTH-01-CA-05
def test_no_confirmar_si_falla_la_creacion_de_la_cuenta():
    world = make_world(fail_add=True)

    with pytest.raises(RuntimeError):
        register(world)

    assert world.unit_work.commits == 0
    assert world.unit_work.rollbacks == 1
