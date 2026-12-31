from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid7

import pytest

from src.modules.auth.application.services.login import LoginService
from src.modules.auth.domain.entities import Account
from src.modules.auth.domain.enums import AccountStatus
from src.modules.auth.domain.exceptions import InvalidCredentialsError

PASSWORD = "passdedana01"
REFRESH_DAYS = 7
DANA = Account(
    id=uuid7(),
    user_id=uuid7(),
    username="dana_01",
    email="dana@correo.com",
    password_hash=f"hash::{PASSWORD}",
)
SOFIA = Account(
    id=uuid7(),
    user_id=uuid7(),
    username="sofia_inactiva",
    email="sofia@correo.com",
    password_hash=f"hash::{PASSWORD}",
    status=AccountStatus.DEACTIVATED,
)


class FakeAccountRepository:
    def __init__(self):
        self.accounts = [DANA, SOFIA]

    def get_by_username(self, username):
        return next((a for a in self.accounts if a.username == username), None)

    def get_by_email(self, email):
        return next((a for a in self.accounts if a.email == email), None)


class FakeRefreshTokenRepository:
    def __init__(self):
        self.tokens = []

    def add(self, token):
        self.tokens.append(token)
        return token


class FakePasswordHasher:
    def __init__(self):
        self.verify_calls = []

    def verify(self, password, password_hash):
        self.verify_calls.append((password, password_hash))
        return password_hash is not None and password_hash == f"hash::{password}"


class FakeTokenProvider:
    def __init__(self):
        self.generated = 0

    def generate_refresh_token(self):
        self.generated += 1
        return f"refresh-{self.generated}"

    def hash_refresh_token(self, token):
        return f"hash::{token}"

    def create_access_token(self, account_id):
        return f"access::{account_id}"


class FakeUnitOfWork:
    def __init__(self):
        self.commits = 0

    def commit(self):
        self.commits += 1


def make_world():
    tokens = FakeRefreshTokenRepository()
    hasher = FakePasswordHasher()
    unit_work = FakeUnitOfWork()
    service = LoginService(
        FakeAccountRepository(), tokens, hasher, FakeTokenProvider(), unit_work, REFRESH_DAYS
    )
    return SimpleNamespace(service=service, tokens=tokens, hasher=hasher, unit_work=unit_work)


def login(world, identifier, password=PASSWORD):
    return world.service.login(identifier=identifier, password=password)


def assert_sin_sesion(world):
    assert world.tokens.tokens == []
    assert world.unit_work.commits == 0


# RF-AUTH-02-CA-01,04
def test_iniciar_sesion_con_credenciales_correctas():
    world = make_world()

    result = login(world, "dana_01")

    stored = world.tokens.tokens[0]
    assert result.access_token == f"access::{DANA.id}"
    assert result.refresh_token == "refresh-1"
    assert stored.account_id == DANA.id
    assert stored.token_hash == "hash::refresh-1"
    assert stored.token_hash != result.refresh_token
    assert stored.revoked_at is None
    assert timedelta(days=6, hours=23) < stored.expires_at - datetime.now(UTC) <= timedelta(days=7)
    assert world.unit_work.commits == 1


# RF-AUTH-02-CA-01
@pytest.mark.parametrize(
    "identifier", ["dana_01", "  DANA_01 ", "dana@correo.com", "DANA@Correo.com"]
)
def test_iniciar_sesion_con_username_o_correo(identifier):
    world = make_world()

    result = login(world, identifier)

    assert result.access_token == f"access::{DANA.id}"
    assert len(world.tokens.tokens) == 1


# RF-AUTH-02-CA-01
def test_permitir_varias_sesiones_abiertas():
    world = make_world()

    first = login(world, "dana_01")
    second = login(world, "dana_01")

    assert first.refresh_token != second.refresh_token
    assert len(world.tokens.tokens) == 2
    assert world.unit_work.commits == 2


# RF-AUTH-02-CA-02,03
def test_rechazar_contrasena_incorrecta():
    world = make_world()

    with pytest.raises(InvalidCredentialsError):
        login(world, "dana_01", password="otra_contrasena")

    assert_sin_sesion(world)


# RF-AUTH-02-CA-03
@pytest.mark.parametrize("identifier", ["usuario_inexistente", "nadie@correo.com"])
def test_rechazar_usuario_inexistente(identifier):
    world = make_world()

    with pytest.raises(InvalidCredentialsError):
        login(world, identifier)

    assert_sin_sesion(world)


# RF-AUTH-02-CA-02,03
def test_rechazar_cuenta_desactivada_con_credenciales_correctas():
    world = make_world()

    with pytest.raises(InvalidCredentialsError):
        login(world, "sofia_inactiva")

    assert_sin_sesion(world)


# RF-AUTH-02-CA-03
def test_verificar_la_contrasena_aunque_la_cuenta_no_exista():
    world = make_world()

    with pytest.raises(InvalidCredentialsError):
        login(world, "usuario_inexistente")

    assert world.hasher.verify_calls == [(PASSWORD, None)]
