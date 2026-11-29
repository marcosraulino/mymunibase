import pytest
from rest_framework.test import APIClient

from municipalities.models import Appointment, Municipality, PublicBody, PublicOfficial

pytestmark = pytest.mark.django_db


class TestAuthentication:
    @pytest.mark.parametrize(
        "url",
        [
            "/api/municipalities/",
            "/api/public-bodies/",
            "/api/positions/",
            "/api/public-officials/",
            "/api/appointments/",
        ],
    )
    def test_anonymous_requests_are_rejected(self, url):
        response = APIClient().get(url)

        assert response.status_code == 403


class TestMunicipalityEndpoints:
    def test_lists_municipalities(self, api_client, municipality):
        response = api_client.get("/api/municipalities/")

        assert response.status_code == 200
        assert response.data["count"] == 1
        assert response.data["results"][0]["name"] == "Campinas"

    def test_creates_municipality_with_state_from_ibge_code(self, api_client):
        payload = {"name": "Ribeirão Preto", "ibge_code": "3543402"}

        response = api_client.post("/api/municipalities/", payload)

        assert response.status_code == 201
        assert response.data["state"] == "SP"
        assert Municipality.objects.filter(ibge_code="3543402").exists()

    def test_ignores_state_sent_by_the_client(self, api_client):
        payload = {"name": "Niterói", "state": "SP", "ibge_code": "3303302"}

        response = api_client.post("/api/municipalities/", payload)

        assert response.status_code == 201
        assert response.data["state"] == "RJ"

    def test_rejects_ibge_code_without_state_prefix(self, api_client):
        payload = {"name": "Sumaré", "ibge_code": "9909902"}

        response = api_client.post("/api/municipalities/", payload)

        assert response.status_code == 400
        assert response.data["ibge_code"] == [
            "Os dois primeiros dígitos do código IBGE não correspondem a nenhuma UF."
        ]

    def test_rejects_duplicate_name_in_same_state(self, api_client, municipality):
        payload = {"name": "Campinas", "ibge_code": "3509503"}

        response = api_client.post("/api/municipalities/", payload)

        assert response.status_code == 400
        assert response.data["name"] == ["Já existe um município com este nome nesta UF."]

    def test_rejects_name_differing_only_by_case(self, api_client, municipality):
        payload = {"name": "CAMPINAS", "ibge_code": "3509503"}

        response = api_client.post("/api/municipalities/", payload)

        assert response.status_code == 400
        assert "nome equivalente" in response.data["name"][0]

    def test_removes_extra_spaces_from_name(self, api_client):
        payload = {"name": "  Ribeirão   Preto ", "ibge_code": "3543402"}

        response = api_client.post("/api/municipalities/", payload)

        assert response.status_code == 201
        assert response.data["name"] == "Ribeirão Preto"

    def test_returns_conflict_when_deleting_municipality_with_bodies(self, api_client, public_body):
        response = api_client.delete(f"/api/municipalities/{public_body.municipality_id}/")

        assert response.status_code == 409
        assert Municipality.objects.filter(pk=public_body.municipality_id).exists()


class TestPublicBodyEndpoints:
    def test_creates_public_body_without_acronym(self, api_client, municipality):
        payload = {
            "municipality": municipality.pk,
            "name": "Prefeitura Municipal",
            "kind": "city_hall",
        }

        response = api_client.post("/api/public-bodies/", payload)

        assert response.status_code == 201
        assert response.data["acronym"] == ""

    def test_creates_public_body_with_cnpj_address_and_contacts(self, api_client, municipality):
        payload = {
            "municipality": municipality.pk,
            "name": "Prefeitura Municipal",
            "kind": "city_hall",
            "cnpj": "11.222.333/0001-81",
            "email": "Gabinete@Campinas.SP.gov.br",
            "phone": "(19) 2116-0555",
            "street": "Avenida Anchieta",
            "number": "200",
            "district": "Centro",
            "postal_code": "13015-904",
        }

        response = api_client.post("/api/public-bodies/", payload)

        assert response.status_code == 201
        assert response.data["cnpj"] == "11222333000181"
        assert response.data["email"] == "gabinete@campinas.sp.gov.br"
        assert response.data["postal_code"] == "13015904"

    def test_rejects_invalid_cnpj(self, api_client, municipality):
        payload = {
            "municipality": municipality.pk,
            "name": "Prefeitura Municipal",
            "kind": "city_hall",
            "cnpj": "11.222.333/0001-82",
        }

        response = api_client.post("/api/public-bodies/", payload)

        assert response.status_code == 400
        assert response.data["cnpj"] == ["CNPJ inválido: os dígitos verificadores não conferem."]

    def test_rejects_duplicate_cnpj(self, api_client, public_body):
        public_body.cnpj = "11222333000181"
        public_body.save()
        payload = {
            "municipality": public_body.municipality_id,
            "name": "Prefeitura Municipal",
            "kind": "city_hall",
            "cnpj": "11.222.333/0001-81",
        }

        response = api_client.post("/api/public-bodies/", payload)

        assert response.status_code == 400
        assert response.data["cnpj"] == ["Já existe um órgão com este CNPJ."]
        assert PublicBody.objects.filter(cnpj="11222333000181").count() == 1

    def test_rejects_acronym_outside_municipal_pattern(self, api_client, municipality):
        payload = {
            "municipality": municipality.pk,
            "name": "Secretaria Municipal de Saúde",
            "acronym": "Sec. Saúde",
            "kind": "secretariat",
        }

        response = api_client.post("/api/public-bodies/", payload)

        assert response.status_code == 400
        assert response.data["acronym"] == [
            "A sigla deve conter de 2 a 15 letras maiúsculas, sem espaços, "
            "acentos ou números (ex.: SEMED)."
        ]

    def test_rejects_duplicate_acronym_in_same_municipality(self, api_client, public_body):
        payload = {
            "municipality": public_body.municipality_id,
            "name": "Secretaria Municipal de Esportes",
            "acronym": "SEMED",
            "kind": "secretariat",
        }

        response = api_client.post("/api/public-bodies/", payload)

        assert response.status_code == 400
        assert response.data["non_field_errors"] == [
            "Já existe um órgão com esta sigla neste município."
        ]
        assert PublicBody.objects.filter(acronym="SEMED").count() == 1

    def test_rejects_municipality_name_in_body_name(self, api_client, municipality):
        payload = {
            "municipality": municipality.pk,
            "name": "Câmara Municipal de Campinas",
            "kind": "city_council",
        }

        response = api_client.post("/api/public-bodies/", payload)

        assert response.status_code == 400
        assert "Não repita o nome do município" in response.data["name"][0]

    def test_rejects_unknown_kind(self, api_client, municipality):
        payload = {
            "municipality": municipality.pk,
            "name": "Secretaria Municipal de Obras",
            "kind": "ministry",
        }

        response = api_client.post("/api/public-bodies/", payload)

        assert response.status_code == 400
        assert "kind" in response.data


class TestPositionEndpoints:
    def test_rejects_duplicate_position(self, api_client, position):
        response = api_client.post("/api/positions/", {"name": "Secretário Municipal de Educação"})

        assert response.status_code == 400
        assert response.data["name"] == ["Já existe um cargo com este nome."]


class TestPublicOfficialEndpoints:
    def test_creates_public_official(self, api_client):
        payload = {
            "name": "José Roberto Almeida",
            "email": "Jose.Almeida@Campinas.SP.gov.br",
            "phone": "(19) 3234-5678",
        }

        response = api_client.post("/api/public-officials/", payload)

        assert response.status_code == 201
        assert response.data["email"] == "jose.almeida@campinas.sp.gov.br"

    def test_creates_public_official_with_cpf_and_address(self, api_client):
        payload = {
            "name": "José Roberto Almeida",
            "cpf": "529.982.247-25",
            "street": "Rua Barão de Jaguara",
            "number": "1000",
            "district": "Centro",
            "city": "Campinas",
            "state": "SP",
            "postal_code": "13015-002",
        }

        response = api_client.post("/api/public-officials/", payload)

        assert response.status_code == 201
        assert response.data["cpf"] == "52998224725"
        assert response.data["postal_code"] == "13015002"

    def test_rejects_invalid_cpf(self, api_client):
        payload = {"name": "José Roberto Almeida", "cpf": "529.982.247-24"}

        response = api_client.post("/api/public-officials/", payload)

        assert response.status_code == 400
        assert response.data["cpf"] == ["CPF inválido: os dígitos verificadores não conferem."]

    def test_rejects_duplicate_cpf(self, api_client, public_official):
        public_official.cpf = "52998224725"
        public_official.save()

        response = api_client.post(
            "/api/public-officials/", {"name": "José Roberto Almeida", "cpf": "529.982.247-25"}
        )

        assert response.status_code == 400
        assert response.data["cpf"] == ["Já existe um agente público com este CPF."]

    def test_deletes_public_official_without_appointments(self, api_client, public_official):
        response = api_client.delete(f"/api/public-officials/{public_official.pk}/")

        assert response.status_code == 204

    def test_returns_conflict_when_deleting_official_with_appointments(
        self, api_client, appointment
    ):
        official_id = appointment.public_official_id

        response = api_client.delete(f"/api/public-officials/{official_id}/")

        assert response.status_code == 409
        assert PublicOfficial.objects.filter(pk=official_id).exists()


class TestAppointmentEndpoints:
    def test_creates_appointment(self, api_client, public_official, public_body, position):
        payload = {
            "public_official": public_official.pk,
            "public_body": public_body.pk,
            "position": position.pk,
            "start_date": "2025-01-01",
        }

        response = api_client.post("/api/appointments/", payload)

        assert response.status_code == 201
        assert response.data["is_current"] is True

    def test_ends_appointment(self, api_client, appointment):
        response = api_client.patch(
            f"/api/appointments/{appointment.pk}/", {"end_date": "2026-06-30"}
        )

        assert response.status_code == 200
        assert response.data["is_current"] is False

    def test_rejects_end_date_before_start_date(self, api_client, appointment):
        response = api_client.patch(
            f"/api/appointments/{appointment.pk}/", {"end_date": "2024-12-31"}
        )

        assert response.status_code == 400
        assert response.data["non_field_errors"] == [
            "A data de término não pode ser anterior à data de início."
        ]

    def test_rejects_duplicate_current_appointment(self, api_client, appointment):
        payload = {
            "public_official": appointment.public_official_id,
            "public_body": appointment.public_body_id,
            "position": appointment.position_id,
        }

        response = api_client.post("/api/appointments/", payload)

        assert response.status_code == 400
        assert response.data["non_field_errors"] == ["Este agente já ocupa este cargo neste órgão."]
        assert Appointment.objects.count() == 1

    def test_deletes_appointment(self, api_client, appointment):
        response = api_client.delete(f"/api/appointments/{appointment.pk}/")

        assert response.status_code == 204
