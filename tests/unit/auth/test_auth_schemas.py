import pytest
from pydantic import ValidationError

from src.modules.auth.presentation.v1.schemas import (
    ChangeEmailRequest,
    ChangePasswordRequest,
    DeactivateAccountRequest,
    LoginRequest,
    RegisterRequest,
)

VALID_REGISTER = {
    "username": "dana_01",
    "email": "dana@correo.com",
    "password": "passdedana01",
    "first_name": "Dana",
}
LONG_EMAIL = "a" * 64 + "@" + ".".join(["b" * 63] * 3) + ".com"
INVALID_EMAILS = ["sin-arroba", "a@", "@correo.com", "dana @correo.com"]


def register(**overrides):
    return RegisterRequest(**{**VALID_REGISTER, **overrides})


# RF-AUTH-01-CA-03
def test_aceptar_registro_con_datos_validos():
    request = register()

    assert request.username == "dana_01"
    assert request.email == "dana@correo.com"
    assert request.first_name == "Dana"
    assert request.last_name is None


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("username", ["abc", "a" * 30, "d_a.n-a", "DANA_01"])
def test_aceptar_username_valido(username):
    assert register(username=username).username == username


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("username", ["ab", "a" * 31, "dana 01", "dana@01", "dañá", "dana/01"])
def test_rechazar_username_invalido(username):
    with pytest.raises(ValidationError):
        register(username=username)


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("email", INVALID_EMAILS)
def test_rechazar_correo_con_formato_invalido(email):
    with pytest.raises(ValidationError):
        register(email=email)


# RF-AUTH-01-CA-03
def test_rechazar_correo_de_mas_de_255_caracteres():
    with pytest.raises(ValidationError):
        register(email=LONG_EMAIL)


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("password", ["a" * 12, "a" * 128])
def test_aceptar_contrasena_en_los_limites(password):
    assert register(password=password).password == password


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("password", ["a" * 11, "a" * 129])
def test_rechazar_contrasena_fuera_de_los_limites(password):
    with pytest.raises(ValidationError):
        register(password=password)


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("first_name", ["", "   ", "a" * 101])
def test_rechazar_nombre_invalido(first_name):
    with pytest.raises(ValidationError):
        register(first_name=first_name)


# RF-AUTH-01-CA-03
def test_aceptar_nombre_de_100_caracteres_y_quitar_espacios():
    assert register(first_name="a" * 100).first_name == "a" * 100
    assert register(first_name="  Dana  ").first_name == "Dana"


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("last_name", ["", "a" * 101])
def test_rechazar_apellido_invalido(last_name):
    with pytest.raises(ValidationError):
        register(last_name=last_name)


# RF-AUTH-01-CA-03
def test_aceptar_apellido_valido_o_nulo():
    assert register(last_name="Gómez").last_name == "Gómez"
    assert register(last_name=None).last_name is None


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("field", ["role", "status", "is_admin"])
def test_rechazar_campos_desconocidos_en_el_registro(field):
    with pytest.raises(ValidationError):
        register(**{field: "x"})


# RF-AUTH-01-CA-03
@pytest.mark.parametrize("field", ["username", "email", "password", "first_name"])
def test_rechazar_registro_sin_campos_obligatorios(field):
    data = {key: value for key, value in VALID_REGISTER.items() if key != field}

    with pytest.raises(ValidationError):
        RegisterRequest(**data)


# RF-AUTH-02
def test_aceptar_login_con_identificador_y_contrasena():
    request = LoginRequest(identifier="dana_01", password="passdedana01")

    assert request.identifier == "dana_01"


# RF-AUTH-02
@pytest.mark.parametrize(
    "data",
    [
        {"identifier": "", "password": "passdedana01"},
        {"identifier": "dana_01", "password": ""},
        {"identifier": "a" * 256, "password": "passdedana01"},
        {"identifier": "dana_01", "password": "a" * 129},
    ],
)
def test_rechazar_login_con_datos_invalidos(data):
    with pytest.raises(ValidationError):
        LoginRequest(**data)


# RF-AUTH-06-CA-02
@pytest.mark.parametrize("new_password", ["a" * 12, "a" * 128])
def test_aceptar_nueva_contrasena_en_los_limites(new_password):
    request = ChangePasswordRequest(current_password="clave_actual", new_password=new_password)

    assert request.new_password == new_password


# RF-AUTH-06-CA-02
@pytest.mark.parametrize(
    "data",
    [
        {"current_password": "clave_actual", "new_password": "a" * 11},
        {"current_password": "clave_actual", "new_password": "a" * 129},
        {"current_password": "", "new_password": "a" * 12},
        {"current_password": "a" * 129, "new_password": "a" * 12},
        {"current_password": "clave_actual", "new_password": "a" * 12, "otro": "x"},
    ],
)
def test_rechazar_cambio_de_contrasena_invalido(data):
    with pytest.raises(ValidationError):
        ChangePasswordRequest(**data)


# RF-AUTH-08-CA-02
def test_aceptar_cambio_de_correo_valido():
    request = ChangeEmailRequest(new_email="nuevo@correo.com", current_password="clave_actual")

    assert request.new_email == "nuevo@correo.com"


# RF-AUTH-08-CA-02
@pytest.mark.parametrize("new_email", [*INVALID_EMAILS, LONG_EMAIL])
def test_rechazar_correo_nuevo_invalido(new_email):
    with pytest.raises(ValidationError):
        ChangeEmailRequest(new_email=new_email, current_password="clave_actual")


# RF-AUTH-08-CA-02
@pytest.mark.parametrize(
    "data",
    [
        {"new_email": "nuevo@correo.com", "current_password": ""},
        {"new_email": "nuevo@correo.com"},
        {"new_email": "nuevo@correo.com", "current_password": "clave_actual", "otro": "x"},
    ],
)
def test_rechazar_cambio_de_correo_sin_contrasena_valida_o_con_campos_extra(data):
    with pytest.raises(ValidationError):
        ChangeEmailRequest(**data)


# RF-AUTH-09-CA-01
def test_aceptar_desactivacion_con_contrasena():
    assert DeactivateAccountRequest(current_password="clave_actual").current_password


# RF-AUTH-09-CA-01
@pytest.mark.parametrize(
    "data",
    [
        {},
        {"current_password": ""},
        {"current_password": "a" * 129},
        {"current_password": "clave_actual", "otro": "x"},
    ],
)
def test_rechazar_desactivacion_con_cuerpo_invalido(data):
    with pytest.raises(ValidationError):
        DeactivateAccountRequest(**data)
