from dataclasses import dataclass
from ..roster.contracts import int_value
from ..taxonomy.contracts import ident


@dataclass(frozen=True, slots=True)
class Profile:
    client: str
    version: int
    mode: str
    dictionary: str
    boards: tuple[str,...]

    @classmethod
    def read(cls,body):
        version=int_value(body['version'],1,2**31-1)
        mode=body['schema']
        if mode not in ('leaf','family'):
            raise ValueError('schema must be leaf or family')
        boards=body['boards']
        if not isinstance(boards,list) or not boards or len(boards)>1000:
            raise ValueError('one to 1000 boards required')
        return cls(ident(body['client']),version,mode,ident(body['dictionary']),tuple(sorted(set(map(ident,boards)))))

    def as_dict(self):
        return {'client':self.client,'version':self.version,'schema':self.mode,'dictionary':self.dictionary,'boards':list(self.boards)}
