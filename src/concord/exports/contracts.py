from dataclasses import dataclass
from ..taxonomy.contracts import ident


@dataclass(frozen=True, slots=True)
class Offer:
    export: str
    board: str

    @classmethod
    def read(cls, data):
        return cls(ident(data['export']), ident(data['board']))
