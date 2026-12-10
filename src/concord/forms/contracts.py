from dataclasses import dataclass

from ..roster.contracts import int_value
from ..taxonomy.contracts import ident


@dataclass(frozen=True, slots=True)
class Judgment:
    board: str
    clip: str
    role: str
    by: str
    revision: int
    dictionary: str
    label: str

    @classmethod
    def read(cls, board, row):
        return cls(ident(board),ident(row['clip']),ident(row['role']),ident(row['by']),
                   int_value(row['revision'],1,2**31-1),ident(row['dictionary']),ident(row['label']))

    def identity(self):
        return self.board,self.clip,self.role,self.revision

    def row(self):
        return (*self.identity(),self.by,self.dictionary,self.label)
