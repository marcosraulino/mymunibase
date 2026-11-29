from datetime import date

import pytest
from rest_framework.test import APIClient

from municipalities.models import Appointment, Municipality, Position, PublicBody, PublicOfficial


@pytest.fixture
def municipality(db):
    return Municipality.objects.create(name="Campinas", ibge_code="3509502")


@pytest.fixture
def public_body(municipality):
    return PublicBody.objects.create(
        municipality=municipality,
        name="Secretaria Municipal de Educação",
        acronym="SEMED",
        kind=PublicBody.Kind.SECRETARIAT,
    )


@pytest.fixture
def position(db):
    return Position.objects.create(name="Secretário Municipal de Educação")


@pytest.fixture
def public_official(db):
    return PublicOfficial.objects.create(
        name="Maria Aparecida dos Santos",
        email="maria.santos@campinas.sp.gov.br",
        phone="(19) 99876-5432",
    )


@pytest.fixture
def appointment(public_official, public_body, position):
    return Appointment.objects.create(
        public_official=public_official,
        public_body=public_body,
        position=position,
        start_date=date(2025, 1, 1),
    )


@pytest.fixture
def api_client(django_user_model):
    user = django_user_model.objects.create_user(
        username="ana.oliveira",
        password="senha-forte-de-teste",
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return client
