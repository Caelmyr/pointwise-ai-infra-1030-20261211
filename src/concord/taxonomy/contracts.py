from dataclasses import dataclass
from re import fullmatch


def ident(value):
    if not isinstance(value, str) or not fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9-]{0,63}', value):
        raise ValueError(f'invalid code {value!r}')
    return value


def prose(value, upper=200):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= upper:
        raise ValueError(f'expected nonempty text up to {upper} characters')
    return value.strip()


@dataclass(frozen=True, slots=True)
class Label:
    code: str
    family: str
    meaning: str

    @classmethod
    def read(cls, item):
        return cls(ident(item['code']), ident(item['family']), prose(item['meaning']))


@dataclass(frozen=True, slots=True)
class Dictionary:
    version: str
    bridge: str
    language: str
    labels: tuple[Label, ...]

    @classmethod
    def read(cls, body):
        if not isinstance(body['labels'], list) or not 1 <= len(body['labels']) <= 2000:
            raise ValueError('dictionary must have 1..2000 definitions')
        labels = tuple(sorted(map(Label.read, body['labels']), key=lambda row: row.code))
        if len({row.code for row in labels}) != len(labels):
            raise ValueError('repeated label code')
        return cls(ident(body['dictionary']), ident(body['bridge']), ident(body['language']), labels)
