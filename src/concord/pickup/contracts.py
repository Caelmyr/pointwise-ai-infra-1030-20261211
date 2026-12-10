from dataclasses import dataclass
from re import fullmatch
from ..taxonomy.contracts import ident


def ticket_id(value):
    if not isinstance(value,str) or not fullmatch('[0-9a-f]{32}',value):
        raise ValueError('malformed pickup ticket')
    return value


@dataclass(frozen=True,slots=True)
class Collection:
    client: str
    export: str
    request: str

    @classmethod
    def read(cls,body):
        return cls(ident(body['client']),ident(body['export']),ident(body['request']))
