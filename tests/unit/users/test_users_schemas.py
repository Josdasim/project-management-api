import pytest
from pydantic import ValidationError

from src.modules.users.presentation.v1.schemas import ProfileUpdateRequest, UserSearchParams


# RF-USER-02-CA-01
def test_aceptar_nombre_y_apellido_validos():
    request = ProfileUpdateRequest(first_name="Daniela", last_name="Pérez")

    assert request.first_name == "Daniela"
    assert request.last_name == "Pérez"


# RF-USER-02-CA-01
def test_quitar_espacios_y_aceptar_100_caracteres():
    assert ProfileUpdateRequest(first_name="  Dana  ").first_name == "Dana"
    assert ProfileUpdateRequest(first_name="a" * 100).first_name == "a" * 100
    assert ProfileUpdateRequest(last_name="a" * 100).last_name == "a" * 100


# RF-USER-02-CA-01
@pytest.mark.parametrize("field", ["first_name", "last_name"])
def test_rechazar_nombre_o_apellido_de_mas_de_100_caracteres(field):
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(**{field: "a" * 101})


# RF-USER-02-CA-05
@pytest.mark.parametrize("first_name", [None, "", "   "])
def test_rechazar_nombre_nulo_o_vacio(first_name):
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(first_name=first_name)


# RF-USER-02-CA-05
def test_rechazar_apellido_vacio_pero_aceptar_nulo():
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(last_name="")

    assert ProfileUpdateRequest(last_name=None).last_name is None


# RF-USER-02-CA-04
@pytest.mark.parametrize(
    "data",
    [{}, {"last_name": "Pérez"}, {"first_name": "Daniela"}, {"last_name": None}],
)
def test_incluir_solo_los_campos_enviados(data):
    request = ProfileUpdateRequest(**data)

    assert request.model_dump(exclude_unset=True) == data


# RF-USER-02-CA-02,03
@pytest.mark.parametrize("field", ["id", "username", "email", "password", "role"])
def test_rechazar_campos_que_no_son_del_perfil(field):
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(**{field: "x"})


# RF-USER-03-CA-01
@pytest.mark.parametrize("params", [{"username": "dana_01"}, {"email": "dana@correo.com"}])
def test_aceptar_busqueda_con_un_solo_criterio(params):
    search = UserSearchParams(**params)

    assert search.model_dump(exclude_none=True) == params


# RF-USER-03-CA-01
@pytest.mark.parametrize(
    "params",
    [
        {},
        {"username": "dana_01", "email": "dana@correo.com"},
        {"username": ""},
        {"email": ""},
        {"username": "a" * 31},
        {"email": "a" * 256},
        {"nombre": "dana"},
    ],
)
def test_rechazar_busqueda_invalida(params):
    with pytest.raises(ValidationError):
        UserSearchParams(**params)
