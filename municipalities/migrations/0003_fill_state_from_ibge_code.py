"""Fill the state of each municipality from the first two digits of its IBGE code.

Municipalities whose IBGE code does not match any state, or whose corrected state would clash
with another municipality of the same name, are left unchanged and reported by ``check_data``.
"""

from django.db import migrations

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


def fill_state_from_ibge_code(apps, schema_editor):
    Municipality = apps.get_model("municipalities", "Municipality")
    for municipality in Municipality.objects.all():
        state = IBGE_STATE_PREFIXES.get(municipality.ibge_code[:2])
        if not state or state == municipality.state:
            continue
        clash = Municipality.objects.filter(name=municipality.name, state=state).exists()
        if not clash:
            municipality.state = state
            municipality.save(update_fields=["state"])


class Migration(migrations.Migration):
    dependencies = [
        ("municipalities", "0002_municipality_state_from_ibge_code"),
    ]

    operations = [
        migrations.RunPython(fill_state_from_ibge_code, migrations.RunPython.noop),
    ]
