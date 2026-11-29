"""Domain models for client municipalities, public bodies and public officials."""

import re
import unicodedata

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q

from .documents import (
    format_cnpj,
    format_cpf,
    format_postal_code,
    validate_cnpj,
    validate_cpf,
    validate_postal_code,
)
from .fields import NormalizedCodeField

ibge_code_validator = RegexValidator(
    regex=r"^\d{7}$",
    message="O código IBGE deve conter exatamente 7 dígitos numéricos.",
)

acronym_validator = RegexValidator(
    regex=r"^[A-Z]{2,15}$",
    message=(
        "A sigla deve conter de 2 a 15 letras maiúsculas, sem espaços, "
        "acentos ou números (ex.: SEMED)."
    ),
)

phone_validator = RegexValidator(
    regex=r"^\(\d{2}\) \d{4,5}-\d{4}$",
    message="Informe o telefone no formato (99) 99999-9999 ou (99) 9999-9999.",
)

# The first two digits of an IBGE municipality code identify its state.
IBGE_STATE_PREFIXES = {
    "11": "RO",
    "12": "AC",
    "13": "AM",
    "14": "RR",
    "15": "PA",
    "16": "AP",
    "17": "TO",
    "21": "MA",
    "22": "PI",
    "23": "CE",
    "24": "RN",
    "25": "PB",
    "26": "PE",
    "27": "AL",
    "28": "SE",
    "29": "BA",
    "31": "MG",
    "32": "ES",
    "33": "RJ",
    "35": "SP",
    "41": "PR",
    "42": "SC",
    "43": "RS",
    "50": "MS",
    "51": "MT",
    "52": "GO",
    "53": "DF",
}


def state_from_ibge_code(ibge_code):
    """Return the state (UF) identified by the first two digits of an IBGE code, if any."""
    return IBGE_STATE_PREFIXES.get((ibge_code or "")[:2])


def normalize_spaces(value):
    """Strip leading and trailing whitespace and collapse repeated spaces."""
    return " ".join(value.split())


def comparison_key(value):
    """Return a version of the text that ignores case, accents and extra spaces."""
    decomposed = unicodedata.normalize("NFKD", normalize_spaces(value).casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def validate_unique_name(queryset, instance, duplicate_message, equivalent_message):
    """Reject a name already used in ``queryset``, ignoring case, accents and extra spaces."""
    key = comparison_key(instance.name)
    others = queryset.exclude(pk=instance.pk).values_list("name", flat=True)
    existing = next((other for other in others if comparison_key(other) == key), None)
    if existing is None:
        return
    if existing == instance.name:
        raise ValidationError({"name": duplicate_message})
    raise ValidationError(
        {
            "name": (
                f"{equivalent_message}: “{existing}”. "
                "A comparação ignora maiúsculas, acentos e espaços extras."
            )
        }
    )


class TimeStampedModel(models.Model):
    """Abstract base model that tracks creation and update timestamps."""

    created_at = models.DateTimeField("criado em", auto_now_add=True)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        abstract = True


class Address(models.Model):
    """Abstract base model with the fields of a Brazilian address (all optional)."""

    street = models.CharField(
        "logradouro", max_length=150, blank=True, help_text="Ex.: Avenida Anchieta."
    )
    number = models.CharField(
        "número", max_length=10, blank=True, help_text="Use S/N quando não houver número."
    )
    complement = models.CharField("complemento", max_length=100, blank=True)
    district = models.CharField("bairro", max_length=100, blank=True)
    postal_code = NormalizedCodeField(
        "CEP",
        max_length=8,
        input_max_length=9,
        blank=True,
        validators=[validate_postal_code],
        help_text="Pode ser digitado com ou sem hífen.",
    )

    class Meta:
        abstract = True

    @property
    def formatted_postal_code(self):
        return format_postal_code(self.postal_code)

    def clean(self):
        super().clean()
        for field in ("street", "number", "complement", "district"):
            setattr(self, field, normalize_spaces(getattr(self, field)))


class Municipality(TimeStampedModel):
    """A client municipality served by the service provider."""

    class State(models.TextChoices):
        AC = "AC", "Acre"
        AL = "AL", "Alagoas"
        AP = "AP", "Amapá"
        AM = "AM", "Amazonas"
        BA = "BA", "Bahia"
        CE = "CE", "Ceará"
        DF = "DF", "Distrito Federal"
        ES = "ES", "Espírito Santo"
        GO = "GO", "Goiás"
        MA = "MA", "Maranhão"
        MT = "MT", "Mato Grosso"
        MS = "MS", "Mato Grosso do Sul"
        MG = "MG", "Minas Gerais"
        PA = "PA", "Pará"
        PB = "PB", "Paraíba"
        PR = "PR", "Paraná"
        PE = "PE", "Pernambuco"
        PI = "PI", "Piauí"
        RJ = "RJ", "Rio de Janeiro"
        RN = "RN", "Rio Grande do Norte"
        RS = "RS", "Rio Grande do Sul"
        RO = "RO", "Rondônia"
        RR = "RR", "Roraima"
        SC = "SC", "Santa Catarina"
        SP = "SP", "São Paulo"
        SE = "SE", "Sergipe"
        TO = "TO", "Tocantins"

    name = models.CharField("nome", max_length=100)
    state = models.CharField(
        "UF",
        max_length=2,
        choices=State.choices,
        editable=False,
        help_text="Preenchida automaticamente a partir do código IBGE.",
    )
    ibge_code = models.CharField(
        "código IBGE",
        max_length=7,
        unique=True,
        validators=[ibge_code_validator],
        error_messages={"unique": "Já existe um município com este código IBGE."},
        help_text="Código de 7 dígitos atribuído pelo IBGE ao município.",
    )

    class Meta:
        verbose_name = "município"
        verbose_name_plural = "municípios"
        ordering = ["name", "state"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "state"],
                name="unique_municipality_name_per_state",
                violation_error_message="Já existe um município com este nome nesta UF.",
            ),
        ]

    def __str__(self):
        return f"{self.name}/{self.state}"

    def save(self, *args, **kwargs):
        self.state = state_from_ibge_code(self.ibge_code) or self.state
        super().save(*args, **kwargs)

    def clean_fields(self, exclude=None):
        # The state is filled from the IBGE code, so it is never validated as user input.
        super().clean_fields(exclude={*(exclude or ()), "state"})

    def clean(self):
        super().clean()
        self.name = normalize_spaces(self.name)
        if not re.fullmatch(r"\d{7}", self.ibge_code or ""):
            return

        state = state_from_ibge_code(self.ibge_code)
        if not state:
            raise ValidationError(
                {
                    "ibge_code": (
                        "Os dois primeiros dígitos do código IBGE não correspondem a nenhuma UF."
                    )
                }
            )
        self.state = state

        if self.name:
            validate_unique_name(
                Municipality.objects.filter(state=self.state),
                self,
                "Já existe um município com este nome nesta UF.",
                "Já existe um município com nome equivalente nesta UF",
            )


class PublicBody(TimeStampedModel, Address):
    """A public body (city hall, secretariat, etc.) belonging to a municipality.

    The address fields refer to the headquarters. City and state come from the municipality.
    """

    class Kind(models.TextChoices):
        CITY_HALL = "city_hall", "Prefeitura"
        SECRETARIAT = "secretariat", "Secretaria"
        CITY_COUNCIL = "city_council", "Câmara Municipal"
        AUTARCHY = "autarchy", "Autarquia"
        FOUNDATION = "foundation", "Fundação"
        OTHER = "other", "Outro"

    municipality = models.ForeignKey(
        Municipality,
        verbose_name="município",
        on_delete=models.PROTECT,
        related_name="public_bodies",
    )
    name = models.CharField("nome", max_length=150)
    acronym = models.CharField(
        "sigla",
        max_length=15,
        blank=True,
        validators=[acronym_validator],
        help_text="Opcional. Use letras maiúsculas sem espaços (ex.: SEMED).",
    )
    kind = models.CharField("tipo", max_length=20, choices=Kind.choices)
    cnpj = NormalizedCodeField(
        "CNPJ",
        max_length=14,
        input_max_length=18,
        blank=True,
        validators=[validate_cnpj],
        error_messages={"unique": "Já existe um órgão com este CNPJ."},
        help_text=(
            "Opcional. Preencha apenas com o CNPJ próprio do órgão. "
            "Pode ser digitado com ou sem pontuação."
        ),
    )
    email = models.EmailField(
        "e-mail institucional",
        blank=True,
        help_text="Opcional. Contato geral do órgão, que não muda com a troca de agentes.",
    )
    phone = models.CharField(
        "telefone institucional",
        max_length=15,
        blank=True,
        validators=[phone_validator],
        help_text="Opcional. Formato: (99) 99999-9999 ou (99) 9999-9999.",
    )

    class Meta:
        verbose_name = "órgão público"
        verbose_name_plural = "órgãos públicos"
        ordering = ["municipality__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["municipality", "name"],
                name="unique_public_body_name_per_municipality",
                violation_error_message="Já existe um órgão com este nome neste município.",
            ),
            models.UniqueConstraint(
                fields=["municipality", "acronym"],
                condition=~Q(acronym=""),
                name="unique_public_body_acronym_per_municipality",
                violation_error_message="Já existe um órgão com esta sigla neste município.",
            ),
            models.UniqueConstraint(
                fields=["cnpj"],
                condition=~Q(cnpj=""),
                name="unique_public_body_cnpj",
                violation_error_message="Já existe um órgão com este CNPJ.",
            ),
        ]

    def __str__(self):
        label = f"{self.name} ({self.acronym})" if self.acronym else self.name
        return f"{label} - {self.municipality}"

    @property
    def formatted_cnpj(self):
        return format_cnpj(self.cnpj)

    def clean(self):
        super().clean()
        self.name = normalize_spaces(self.name)
        self.email = self.email.lower()
        if not self.name or not self.municipality_id:
            return

        municipality_name = re.escape(comparison_key(self.municipality.name))
        if re.search(rf"\b{municipality_name}\b", comparison_key(self.name)):
            raise ValidationError(
                {
                    "name": (
                        "Não repita o nome do município no nome do órgão: o município já está "
                        "vinculado ao cadastro (ex.: use “Prefeitura Municipal”)."
                    )
                }
            )

        validate_unique_name(
            PublicBody.objects.filter(municipality_id=self.municipality_id),
            self,
            "Já existe um órgão com este nome neste município.",
            "Já existe um órgão com nome equivalente neste município",
        )


class Position(TimeStampedModel):
    """A position (job title) that public officials can hold."""

    name = models.CharField(
        "nome",
        max_length=100,
        unique=True,
        error_messages={"unique": "Já existe um cargo com este nome."},
    )

    class Meta:
        verbose_name = "cargo"
        verbose_name_plural = "cargos"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        self.name = normalize_spaces(self.name)
        validate_unique_name(
            Position.objects.all(),
            self,
            "Já existe um cargo com este nome.",
            "Já existe um cargo com nome equivalente",
        )


class PublicOfficial(TimeStampedModel, Address):
    """A public official (a person), whose positions are recorded as appointments.

    CPF and address are personal data (LGPD): they are optional and should only be filled when
    needed for the documents prepared for the official.
    """

    name = models.CharField("nome", max_length=150)
    cpf = NormalizedCodeField(
        "CPF",
        max_length=11,
        input_max_length=14,
        blank=True,
        validators=[validate_cpf],
        error_messages={"unique": "Já existe um agente público com este CPF."},
        help_text="Opcional. Pode ser digitado com ou sem pontuação.",
    )
    email = models.EmailField("e-mail", blank=True)
    phone = models.CharField(
        "telefone",
        max_length=15,
        blank=True,
        validators=[phone_validator],
        help_text="Formato: (99) 99999-9999 ou (99) 9999-9999.",
    )
    city = models.CharField("cidade", max_length=100, blank=True)
    state = models.CharField("UF", max_length=2, choices=Municipality.State.choices, blank=True)

    class Meta:
        verbose_name = "agente público"
        verbose_name_plural = "agentes públicos"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["cpf"],
                condition=~Q(cpf=""),
                name="unique_public_official_cpf",
                violation_error_message="Já existe um agente público com este CPF.",
            ),
        ]

    def __str__(self):
        return self.name

    @property
    def formatted_cpf(self):
        return format_cpf(self.cpf)

    def clean(self):
        super().clean()
        self.name = normalize_spaces(self.name)
        self.email = self.email.lower()
        self.city = normalize_spaces(self.city)


class Appointment(TimeStampedModel):
    """A public official holding a position in a public body during a period of time."""

    public_official = models.ForeignKey(
        PublicOfficial,
        verbose_name="agente público",
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    public_body = models.ForeignKey(
        PublicBody,
        verbose_name="órgão público",
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    position = models.ForeignKey(
        Position,
        verbose_name="cargo",
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    start_date = models.DateField(
        "início",
        null=True,
        blank=True,
        help_text="Opcional. Data em que o agente assumiu o cargo.",
    )
    end_date = models.DateField(
        "término",
        null=True,
        blank=True,
        help_text="Deixe em branco enquanto o agente estiver no cargo.",
    )

    class Meta:
        verbose_name = "ocupação de cargo"
        verbose_name_plural = "ocupações de cargo"
        ordering = ["public_official__name", "-start_date"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(start_date__isnull=True)
                    | Q(end_date__isnull=True)
                    | Q(end_date__gte=F("start_date"))
                ),
                name="appointment_end_date_after_start_date",
                violation_error_message="A data de término não pode ser anterior à data de início.",
            ),
            models.UniqueConstraint(
                fields=["public_official", "public_body", "position"],
                condition=Q(end_date__isnull=True),
                name="unique_current_appointment",
                violation_error_message="Este agente já ocupa este cargo neste órgão.",
            ),
        ]

    def __str__(self):
        return f"{self.public_official.name} - {self.position} ({self.public_body})"

    @property
    def is_current(self):
        return self.end_date is None
