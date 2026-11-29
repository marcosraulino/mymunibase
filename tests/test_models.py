from datetime import date

import pytest
from django.core.exceptions import ValidationError

from municipalities.models import Appointment, Municipality, Position, PublicBody, PublicOfficial

pytestmark = pytest.mark.django_db


class TestMunicipality:
    def test_str_shows_name_and_state(self, municipality):
        assert str(municipality) == "Campinas/SP"

    def test_fills_state_from_ibge_code(self):
        municipality = Municipality(name="Niterói", ibge_code="3303302")

        municipality.full_clean()

        assert municipality.state == Municipality.State.RJ

    def test_state_always_follows_ibge_code_on_save(self):
        municipality = Municipality.objects.create(
            name="Niterói", state=Municipality.State.SP, ibge_code="3303302"
        )

        assert municipality.state == Municipality.State.RJ

    def test_rejects_ibge_code_without_state_prefix(self):
        municipality = Municipality(name="Sumaré", ibge_code="9909902")

        with pytest.raises(ValidationError) as exc:
            municipality.full_clean()

        assert exc.value.message_dict["ibge_code"] == [
            "Os dois primeiros dígitos do código IBGE não correspondem a nenhuma UF."
        ]

    @pytest.mark.parametrize("ibge_code", ["350950", "35095021", "35O9502"])
    def test_rejects_invalid_ibge_code(self, ibge_code):
        municipality = Municipality(name="Sumaré", ibge_code=ibge_code)

        with pytest.raises(ValidationError) as exc:
            municipality.full_clean()

        assert "ibge_code" in exc.value.message_dict

    def test_rejects_duplicate_name_in_same_state(self, municipality):
        duplicate = Municipality(name="Campinas", ibge_code="3509503")

        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()

        assert exc.value.message_dict["name"] == ["Já existe um município com este nome nesta UF."]

    def test_allows_same_name_in_different_states(self, municipality):
        Municipality(name="Campinas", ibge_code="4304507").full_clean()

    @pytest.mark.parametrize("name", ["CAMPINAS", "campinas", "Câmpinas"])
    def test_rejects_name_differing_only_by_case_or_accents(self, municipality, name):
        duplicate = Municipality(name=name, ibge_code="3509503")

        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()

        assert "nome equivalente" in exc.value.message_dict["name"][0]

    def test_removes_extra_spaces_from_name(self):
        municipality = Municipality(name="  São   José dos Campos ", ibge_code="3549904")

        municipality.full_clean()

        assert municipality.name == "São José dos Campos"


class TestPublicBody:
    def test_acronym_is_optional(self, municipality):
        public_body = PublicBody(
            municipality=municipality,
            name="Prefeitura Municipal",
            kind=PublicBody.Kind.CITY_HALL,
        )

        public_body.full_clean()

    @pytest.mark.parametrize("acronym", ["semed", "SE MED", "SEMÉD", "SEMED1", "S"])
    def test_rejects_acronym_outside_municipal_pattern(self, municipality, acronym):
        public_body = PublicBody(
            municipality=municipality,
            name="Secretaria Municipal de Saúde",
            acronym=acronym,
            kind=PublicBody.Kind.SECRETARIAT,
        )

        with pytest.raises(ValidationError) as exc:
            public_body.full_clean()

        assert "acronym" in exc.value.message_dict

    def test_rejects_duplicate_acronym_in_same_municipality(self, public_body):
        duplicate = PublicBody(
            municipality=public_body.municipality,
            name="Secretaria Municipal de Esportes",
            acronym="SEMED",
            kind=PublicBody.Kind.SECRETARIAT,
        )

        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()

        assert "Já existe um órgão com esta sigla neste município." in exc.value.messages

    def test_allows_many_bodies_without_acronym(self, municipality):
        for name in ["Câmara Municipal", "Fundação José Pedro de Oliveira"]:
            PublicBody.objects.create(
                municipality=municipality,
                name=name,
                kind=PublicBody.Kind.OTHER,
            )

        assert PublicBody.objects.filter(acronym="").count() == 2

    def test_rejects_municipality_name_in_body_name(self, municipality):
        public_body = PublicBody(
            municipality=municipality,
            name="Prefeitura Municipal de Campinas",
            kind=PublicBody.Kind.CITY_HALL,
        )

        with pytest.raises(ValidationError) as exc:
            public_body.full_clean()

        assert "Não repita o nome do município" in exc.value.message_dict["name"][0]

    def test_rejects_body_name_differing_only_by_case_or_accents(self, public_body):
        duplicate = PublicBody(
            municipality=public_body.municipality,
            name="SECRETARIA MUNICIPAL DE EDUCACAO",
            kind=PublicBody.Kind.SECRETARIAT,
        )

        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()

        assert "nome equivalente" in exc.value.message_dict["name"][0]

    def test_stores_cnpj_without_punctuation(self, municipality):
        public_body = PublicBody(
            municipality=municipality,
            name="Prefeitura Municipal",
            kind=PublicBody.Kind.CITY_HALL,
            cnpj="11.222.333/0001-81",
        )

        public_body.full_clean()

        assert public_body.cnpj == "11222333000181"
        assert public_body.formatted_cnpj == "11.222.333/0001-81"

    def test_rejects_cnpj_with_wrong_check_digits(self, municipality):
        public_body = PublicBody(
            municipality=municipality,
            name="Prefeitura Municipal",
            kind=PublicBody.Kind.CITY_HALL,
            cnpj="11.222.333/0001-82",
        )

        with pytest.raises(ValidationError) as exc:
            public_body.full_clean()

        assert exc.value.message_dict["cnpj"] == [
            "CNPJ inválido: os dígitos verificadores não conferem."
        ]

    def test_rejects_duplicate_cnpj(self, public_body):
        public_body.cnpj = "11222333000181"
        public_body.save()
        other = PublicBody(
            municipality=public_body.municipality,
            name="Prefeitura Municipal",
            kind=PublicBody.Kind.CITY_HALL,
            cnpj="11.222.333/0001-81",
        )

        with pytest.raises(ValidationError) as exc:
            other.full_clean()

        assert "Já existe um órgão com este CNPJ." in exc.value.messages

    def test_stores_address_and_institutional_contacts(self, municipality):
        public_body = PublicBody(
            municipality=municipality,
            name="Secretaria Municipal de Cultura",
            kind=PublicBody.Kind.SECRETARIAT,
            email="Cultura@Campinas.SP.gov.br",
            phone="(19) 3232-1010",
            street="Avenida  Anchieta",
            number="200",
            district="Centro",
            postal_code="13015-904",
        )

        public_body.full_clean()

        assert public_body.email == "cultura@campinas.sp.gov.br"
        assert public_body.street == "Avenida Anchieta"
        assert public_body.postal_code == "13015904"
        assert public_body.formatted_postal_code == "13015-904"

    @pytest.mark.parametrize(
        ("field", "value"), [("phone", "1932321010"), ("postal_code", "1301-904")]
    )
    def test_rejects_invalid_institutional_phone_and_postal_code(self, municipality, field, value):
        public_body = PublicBody(
            municipality=municipality,
            name="Secretaria Municipal de Cultura",
            kind=PublicBody.Kind.SECRETARIAT,
            **{field: value},
        )

        with pytest.raises(ValidationError) as exc:
            public_body.full_clean()

        assert field in exc.value.message_dict

    def test_str_includes_acronym_when_present(self, public_body):
        assert str(public_body) == "Secretaria Municipal de Educação (SEMED) - Campinas/SP"


class TestPosition:
    def test_rejects_name_differing_only_by_case_or_accents(self, position):
        duplicate = Position(name="secretario municipal de educação")

        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()

        assert "nome equivalente" in exc.value.message_dict["name"][0]


class TestPublicOfficial:
    def test_rejects_invalid_phone(self):
        official = PublicOfficial(name="João Carlos Ferreira", phone="19998765432")

        with pytest.raises(ValidationError) as exc:
            official.full_clean()

        assert "phone" in exc.value.message_dict

    def test_normalizes_email_to_lowercase(self):
        official = PublicOfficial(
            name="João Carlos Ferreira",
            email="Joao.Ferreira@Campinas.SP.gov.br",
        )

        official.full_clean()

        assert official.email == "joao.ferreira@campinas.sp.gov.br"

    def test_cpf_is_optional(self):
        PublicOfficial(name="João Carlos Ferreira").full_clean()

    def test_stores_cpf_without_punctuation(self):
        official = PublicOfficial(name="João Carlos Ferreira", cpf="529.982.247-25")

        official.full_clean()

        assert official.cpf == "52998224725"
        assert official.formatted_cpf == "529.982.247-25"

    def test_rejects_cpf_with_wrong_check_digits(self):
        official = PublicOfficial(name="João Carlos Ferreira", cpf="529.982.247-24")

        with pytest.raises(ValidationError) as exc:
            official.full_clean()

        assert exc.value.message_dict["cpf"] == [
            "CPF inválido: os dígitos verificadores não conferem."
        ]

    def test_rejects_duplicate_cpf(self, public_official):
        public_official.cpf = "52998224725"
        public_official.save()
        other = PublicOfficial(name="Maria A. dos Santos", cpf="529.982.247-25")

        with pytest.raises(ValidationError) as exc:
            other.full_clean()

        assert "Já existe um agente público com este CPF." in exc.value.messages

    def test_stores_personal_address(self):
        official = PublicOfficial(
            name="João Carlos Ferreira",
            street="Rua  Barão de Jaguara",
            number="1000",
            complement="Apto 12",
            district="Centro",
            city="  Valinhos ",
            state=Municipality.State.SP,
            postal_code="13270-000",
        )

        official.full_clean()

        assert official.street == "Rua Barão de Jaguara"
        assert official.city == "Valinhos"
        assert official.postal_code == "13270000"

    def test_str_shows_name(self, public_official):
        assert str(public_official) == "Maria Aparecida dos Santos"


class TestAppointment:
    def test_is_current_while_end_date_is_empty(self, appointment):
        assert appointment.is_current is True

    def test_is_not_current_after_end_date(self, appointment):
        appointment.end_date = date(2026, 6, 30)

        assert appointment.is_current is False

    def test_rejects_end_date_before_start_date(self, public_official, public_body, position):
        appointment = Appointment(
            public_official=public_official,
            public_body=public_body,
            position=position,
            start_date=date(2025, 1, 1),
            end_date=date(2024, 12, 31),
        )

        with pytest.raises(ValidationError) as exc:
            appointment.full_clean()

        assert "A data de término não pode ser anterior à data de início." in exc.value.messages

    def test_rejects_duplicate_current_appointment(self, appointment):
        duplicate = Appointment(
            public_official=appointment.public_official,
            public_body=appointment.public_body,
            position=appointment.position,
        )

        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()

        assert "Este agente já ocupa este cargo neste órgão." in exc.value.messages

    def test_allows_new_appointment_after_previous_one_ended(self, appointment):
        appointment.end_date = date(2026, 6, 30)
        appointment.save()

        Appointment(
            public_official=appointment.public_official,
            public_body=appointment.public_body,
            position=appointment.position,
            start_date=date(2027, 1, 1),
        ).full_clean()

    def test_allows_same_person_in_two_positions(self, appointment, municipality):
        health = PublicBody.objects.create(
            municipality=municipality,
            name="Secretaria Municipal de Saúde",
            acronym="SEMSA",
            kind=PublicBody.Kind.SECRETARIAT,
        )
        health_secretary = Position.objects.create(name="Secretário(a) Municipal de Saúde")

        Appointment(
            public_official=appointment.public_official,
            public_body=health,
            position=health_secretary,
        ).full_clean()

    def test_str_shows_official_position_and_body(self, appointment):
        assert str(appointment) == (
            "Maria Aparecida dos Santos - Secretário Municipal de Educação "
            "(Secretaria Municipal de Educação (SEMED) - Campinas/SP)"
        )
