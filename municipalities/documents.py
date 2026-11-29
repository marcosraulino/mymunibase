"""Normalization, validation and formatting of Brazilian document numbers (CNPJ, CPF and CEP)."""

import re

from django.core.exceptions import ValidationError

CNPJ_FIRST_WEIGHTS = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
CNPJ_SECOND_WEIGHTS = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]


def normalize_code(value):
    """Keep only letters and digits, in uppercase (removes dots, dashes, slashes and spaces)."""
    return re.sub(r"[^0-9A-Za-z]", "", value or "").upper()


def _modulo_11_check_digit(values, weights):
    remainder = sum(value * weight for value, weight in zip(values, weights, strict=True)) % 11
    return 0 if remainder < 2 else 11 - remainder


def validate_cnpj(value):
    """Validate a numeric or alphanumeric CNPJ using its two check digits (modulo 11).

    Since 2026, the Receita Federal also issues CNPJs with uppercase letters in the first
    12 positions. Each character is converted to its ASCII code minus 48 (A = 17, B = 18...).
    """
    cnpj = normalize_code(value)
    if not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", cnpj):
        raise ValidationError("Informe o CNPJ com 14 caracteres (ex.: 00.000.000/0000-00).")

    values = [ord(char) - 48 for char in cnpj]
    first = _modulo_11_check_digit(values[:12], CNPJ_FIRST_WEIGHTS)
    second = _modulo_11_check_digit(values[:13], CNPJ_SECOND_WEIGHTS)
    if len(set(cnpj)) == 1 or values[12:] != [first, second]:
        raise ValidationError("CNPJ inválido: os dígitos verificadores não conferem.")


def validate_cpf(value):
    """Validate a CPF using its two check digits."""
    cpf = normalize_code(value)
    if not re.fullmatch(r"\d{11}", cpf):
        raise ValidationError("Informe o CPF com 11 dígitos (ex.: 000.000.000-00).")

    digits = [int(char) for char in cpf]
    checks = []
    for position in (9, 10):
        weights = range(position + 1, 1, -1)
        total = sum(
            digit * weight for digit, weight in zip(digits[:position], weights, strict=True)
        )
        checks.append(total * 10 % 11 % 10)
    if len(set(cpf)) == 1 or digits[9:] != checks:
        raise ValidationError("CPF inválido: os dígitos verificadores não conferem.")


def validate_postal_code(value):
    """Validate a CEP with 8 digits."""
    if not re.fullmatch(r"\d{8}", normalize_code(value)):
        raise ValidationError("Informe o CEP com 8 dígitos (ex.: 13015-904).")


def format_cnpj(value):
    """Return the CNPJ in the 00.000.000/0000-00 format."""
    if len(value) != 14:
        return value
    return f"{value[:2]}.{value[2:5]}.{value[5:8]}/{value[8:12]}-{value[12:]}"


def format_cpf(value):
    """Return the CPF in the 000.000.000-00 format."""
    if len(value) != 11:
        return value
    return f"{value[:3]}.{value[3:6]}.{value[6:9]}-{value[9:]}"


def format_postal_code(value):
    """Return the CEP in the 00000-000 format."""
    if len(value) != 8:
        return value
    return f"{value[:5]}-{value[5:]}"
