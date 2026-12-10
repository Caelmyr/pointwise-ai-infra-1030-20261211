from dataclasses import dataclass
from ..taxonomy.contracts import ident


@dataclass(frozen=True, slots=True)
class Pair:
    clip: str
    left: dict
    right: dict
    locale: str
    duration: int

    @property
    def matches(self):
        return self.left['label']==self.right['label']

    def row(self):
        return {'clip':self.clip,'locale':self.locale,'left':self.left,'right':self.right,
                'duration_ms':self.duration,'matched':self.matches}


@dataclass(frozen=True, slots=True)
class Query:
    board: str
    locale: str | None

    @classmethod
    def read(cls,data):
        locale=data.get('locale')
        return cls(ident(data['board']),ident(locale) if locale is not None else None)
