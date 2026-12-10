from dataclasses import dataclass
from ..taxonomy.contracts import ident

LEAF='leaf'
FAMILY='family'
GRANULARITIES=(LEAF,FAMILY)

# Exclusion reasons. The first two describe roster clips that never form an
# independent pair; the rest are layer-specific support failures.
MISSING_SIDE='missing_side'
SAME_REVIEWER='same_reviewer'
LEAF_DICTIONARY='leaf_dictionary_mismatch'
NO_COMMON_BRIDGE='no_common_bridge'


@dataclass(frozen=True, slots=True)
class Pair:
    clip: str
    left: dict
    right: dict
    locale: str
    duration: int
    board_dictionary: str
    board_bridge: str

    @property
    def leaf_supported(self):
        # A fine-grained comparison only holds when both receipts use the
        # single dictionary frozen onto the board. Identical display codes from
        # other dictionary versions must not count as a leaf match.
        return (self.left['dictionary'] == self.board_dictionary
                and self.right['dictionary'] == self.board_dictionary)

    @property
    def common_bridge(self):
        bridge = self.left['bridge']
        if bridge != self.right['bridge']:
            return None
        return bridge

    @property
    def family_supported(self):
        bridge = self.common_bridge
        if bridge is None:
            return False
        # Both leaf codes must resolve into a family of the shared ancestor
        # namespace; the stored family comes from each code's own dictionary.
        return bool(bridge)

    def label_at(self, layer):
        if layer == LEAF:
            return self.left['label'], self.right['label']
        return self.left['family'], self.right['family']

    def agrees_at(self, layer):
        if layer == LEAF:
            return self.leaf_supported and self.left['label'] == self.right['label']
        return self.family_supported and self.left['family'] == self.right['family']

    @property
    def matches(self):
        # Backwards-compatible leaf predicate used by the legacy report views.
        return self.agrees_at(LEAF)

    def unsupported_reason(self, layer):
        if layer == LEAF:
            return None if self.leaf_supported else LEAF_DICTIONARY
        if self.common_bridge is None:
            return NO_COMMON_BRIDGE
        return None

    def row(self, layer=None):
        result = {'clip': self.clip, 'locale': self.locale, 'left': self.left, 'right': self.right,
                  'duration_ms': self.duration,
                  'leaf_supported': self.leaf_supported, 'leaf_match': self.agrees_at(LEAF),
                  'family_supported': self.family_supported,
                  'family_bridge': self.common_bridge,
                  'family_match': self.agrees_at(FAMILY)}
        if layer is not None:
            result['matched'] = self.agrees_at(layer)
        else:
            result['matched'] = self.matches
        return result


@dataclass(frozen=True, slots=True)
class Query:
    board: str
    locale: str | None

    @classmethod
    def read(cls,data):
        locale=data.get('locale')
        return cls(ident(data['board']),ident(locale) if locale is not None else None)
