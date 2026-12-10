from dataclasses import dataclass
from ..agreement.contracts import GRANULARITIES, LEAF
from ..taxonomy.contracts import ident


@dataclass(frozen=True, slots=True)
class Offer:
    export: str
    board: str
    granularity: str

    @classmethod
    def read(cls, data):
        granularity=data.get('granularity',LEAF)
        if granularity not in GRANULARITIES:
            raise ValueError('granularity must be leaf or family')
        return cls(ident(data['export']), ident(data['board']), granularity)
