import pytest
from django.core.exceptions import ValidationError

from municipalities.documents import (
    format_cnpj,
    format_postal_code,
    normalize_code,
    validate_cnpj,
    validate_postal_code,
)


def test_normalize_code_removes_punctuation_and_uppercases():
    assert normalize_code(" 12.abc.345/01de-35 ") == "12ABC34501DE35"


@pytest.mark.parametrize("cnpj", ["11.222.333/0001-81", "11222333000181", "12.ABC.345/01DE-35"])
def test_accepts_valid_numeric_and_alphanumeric_cnpj(cnpj):
    validate_cnpj(cnpj)


@pytest.mark.parametrize(
    ("cnpj", "message"),
    [
        ("11.222.333/0001-82", "CNPJ inválido: os dígitos verificadores não conferem."),
        ("12.ABC.345/01DE-36", "CNPJ inválido: os dígitos verificadores não conferem."),
        ("00.000.000/0000-00", "CNPJ inválido: os dígitos verificadores não conferem."),
        ("11.222.333/0001", "Informe o CNPJ com 14 caracteres (ex.: 00.000.000/0000-00)."),
        ("11.222.333/0001-AB", "Informe o CNPJ com 14 caracteres (ex.: 00.000.000/0000-00)."),
    ],
)
def test_rejects_invalid_cnpj(cnpj, message):
    with pytest.raises(ValidationError) as exc:
        validate_cnpj(cnpj)

    assert exc.value.messages == [message]


@pytest.mark.parametrize("postal_code", ["13015-904", "13015904"])
def test_accepts_valid_postal_code(postal_code):
    validate_postal_code(postal_code)


def test_rejects_invalid_postal_code():
    with pytest.raises(ValidationError) as exc:
        validate_postal_code("1301-904")

    assert exc.value.messages == ["Informe o CEP com 8 dígitos (ex.: 13015-904)."]


def test_formats_document_numbers():
    assert format_cnpj("11222333000181") == "11.222.333/0001-81"
    assert format_postal_code("13015904") == "13015-904"
