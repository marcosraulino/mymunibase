"""Custom model fields."""

from django.db import models

from .documents import normalize_code


class NormalizedCodeField(models.CharField):
    """Store official codes (such as CNPJ, CPF and CEP) without punctuation.

    Values can be typed with dots, dashes, slashes or spaces (up to ``input_max_length``
    characters) and are stored with letters and digits only, in uppercase.
    """

    def __init__(self, *args, input_max_length=None, **kwargs):
        self.input_max_length = input_max_length
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.input_max_length is not None:
            kwargs["input_max_length"] = self.input_max_length
        return name, path, args, kwargs

    def to_python(self, value):
        value = super().to_python(value)
        return value if value is None else normalize_code(value)

    def formfield(self, **kwargs):
        if self.input_max_length is not None:
            kwargs.setdefault("max_length", self.input_max_length)
        return super().formfield(**kwargs)
