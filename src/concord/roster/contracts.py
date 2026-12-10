from dataclasses import dataclass
from ..taxonomy.contracts import ident


def int_value(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f'number must be in [{minimum},{maximum}]')
    return value


@dataclass(frozen=True, slots=True)
class Clip:
    clip: str
    locator: str
    length_ms: int
    locale: str

    @classmethod
    def read(cls, item):
        return cls(ident(item['clip']), ident(item['locator']), int_value(item['length_ms'],1,3_600_000),ident(item['locale']))


@dataclass(frozen=True, slots=True)
class Board:
    board: str
    dictionary: str
    roles: tuple[str, str]
    clips: tuple[Clip, ...]

    @classmethod
    def read(cls, body):
        roles = body['roles']
        if not isinstance(roles, list) or len(roles)!=2 or roles[0]==roles[1]:
            raise ValueError('two distinct roles required')
        clips = tuple(sorted(map(Clip.read,body['clips']),key=lambda item:item.clip))
        if len(clips)>100000 or len({clip.clip for clip in clips})!=len(clips):
            raise ValueError('invalid clip roster')
        return cls(ident(body['board']),ident(body['dictionary']),tuple(map(ident,roles)),clips)
