from django.contrib import admin

from .models import Appointment, Municipality, Position, PublicBody, PublicOfficial

admin.site.site_header = "MyMuniBase"
admin.site.site_title = "MyMuniBase"
admin.site.index_title = "Gestão de municípios clientes"


@admin.register(Municipality)
class MunicipalityAdmin(admin.ModelAdmin):
    fields = ["name", "ibge_code", "state"]
    readonly_fields = ["state"]
    list_display = ["name", "state", "ibge_code"]
    list_filter = ["state"]
    search_fields = ["name", "ibge_code"]


@admin.register(PublicBody)
class PublicBodyAdmin(admin.ModelAdmin):
    fieldsets = [
        (None, {"fields": ["municipality", "name", "acronym", "kind", "cnpj"]}),
        ("Contato institucional", {"fields": ["email", "phone"]}),
        (
            "Endereço da sede",
            {"fields": ["street", "number", "complement", "district", "postal_code"]},
        ),
    ]
    list_display = ["name", "acronym", "kind", "municipality", "cnpj_display"]
    list_filter = ["kind", "municipality__state"]
    search_fields = ["name", "acronym", "cnpj", "municipality__name"]
    autocomplete_fields = ["municipality"]
    list_select_related = ["municipality"]

    @admin.display(description="CNPJ", ordering="cnpj")
    def cnpj_display(self, public_body):
        return public_body.formatted_cnpj


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


class AppointmentInline(admin.TabularInline):
    model = Appointment
    fields = ["public_body", "position", "start_date", "end_date"]
    autocomplete_fields = ["public_body", "position"]
    extra = 0


@admin.register(PublicOfficial)
class PublicOfficialAdmin(admin.ModelAdmin):
    fieldsets = [
        (None, {"fields": ["name", "cpf"]}),
        ("Contato", {"fields": ["email", "phone"]}),
        (
            "Endereço",
            {
                "fields": [
                    "street",
                    "number",
                    "complement",
                    "district",
                    "city",
                    "state",
                    "postal_code",
                ]
            },
        ),
    ]
    list_display = ["name", "email", "phone"]
    search_fields = ["name", "email", "cpf"]
    inlines = [AppointmentInline]


class CurrentAppointmentFilter(admin.SimpleListFilter):
    title = "situação"
    parameter_name = "situacao"

    def lookups(self, request, model_admin):
        return [("current", "Em exercício"), ("ended", "Encerrada")]

    def queryset(self, request, queryset):
        if self.value() == "current":
            return queryset.filter(end_date__isnull=True)
        if self.value() == "ended":
            return queryset.filter(end_date__isnull=False)
        return queryset


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = [
        "public_official",
        "position",
        "public_body",
        "start_date",
        "end_date",
        "current",
    ]
    list_filter = [
        CurrentAppointmentFilter,
        "public_body__kind",
        "public_body__municipality__state",
    ]
    search_fields = ["public_official__name", "position__name", "public_body__name"]
    autocomplete_fields = ["public_official", "public_body", "position"]
    list_select_related = ["public_official", "position", "public_body__municipality"]

    @admin.display(boolean=True, description="em exercício")
    def current(self, appointment):
        return appointment.is_current
