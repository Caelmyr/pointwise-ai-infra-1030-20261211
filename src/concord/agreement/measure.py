from collections import Counter
from fractions import Fraction
from .contracts import FAMILY, LEAF, Pair


def correlate(roles, clips, active, board_dictionary, board_bridge):
    role_a,role_b=roles
    linked=[]
    pending=[]
    same_owner=[]
    for key, meta in clips.items():
        slots=active.get(key,{})
        left=slots.get(role_a)
        right=slots.get(role_b)
        if left is None or right is None:
            pending.append(key)
            continue
        if left['by']==right['by']:
            same_owner.append(key)
            continue
        linked.append(Pair(key,left,right,meta['locale'],meta['length_ms'],board_dictionary,board_bridge))
    return linked,pending,same_owner


def layer_stats(pairs, layer):
    # One block per granularity. A pair only enters the denominator when the
    # layer is supported for it; agreement null means the denominator was zero.
    supported=[pair for pair in pairs if (pair.leaf_supported if layer==LEAF else pair.family_supported)]
    total=len(supported)
    matches=sum(pair.agrees_at(layer) for pair in supported)
    left=Counter(pair.label_at(layer)[0] for pair in supported)
    right=Counter(pair.label_at(layer)[1] for pair in supported)
    if total:
        agreement=Fraction(matches,total)
        expected=Fraction(sum(left[code]*right[code] for code in left),total**2)
        kappa=(agreement-expected)/(1-expected) if expected!=1 else None
    else:
        agreement=expected=kappa=None
    total_time=sum(pair.duration for pair in supported)
    pass_time=sum(pair.duration for pair in supported if pair.agrees_at(layer))
    return {'layer':layer,'comparable':total,'same':matches,
            'agreement':None if agreement is None else str(agreement),
            'chance':None if expected is None else str(expected),
            'kappa':None if kappa is None else str(kappa),
            'duration_ms':total_time,'matching_ms':pass_time,
            'left_counts':dict(sorted(left.items())),'right_counts':dict(sorted(right.items()))}


def score(pairs):
    # Legacy flat view, kept as the leaf layer plus its historical key names.
    block=layer_stats(pairs,LEAF)
    return {'paired':block['comparable'],'same_labels':block['same'],
            'agreement':block['agreement'],'chance':block['chance'],'kappa':block['kappa'],
            'duration_ms':block['duration_ms'],'matching_ms':block['matching_ms'],
            'left_counts':block['left_counts'],'right_counts':block['right_counts']}


def unsupported_rows(pairs, layer):
    rows=[]
    for pair in pairs:
        reason=pair.unsupported_reason(layer)
        if reason is None:
            continue
        entry={'clip':pair.clip,'locale':pair.locale,'reason':reason,
               'left_dictionary':pair.left['dictionary'],'right_dictionary':pair.right['dictionary']}
        if layer==FAMILY:
            entry['left_bridge']=pair.left['bridge']
            entry['right_bridge']=pair.right['bridge']
        rows.append(entry)
    return sorted(rows,key=lambda row:row['clip'])


def confusion(pairs, layer=LEAF):
    eligible=[pair for pair in pairs if (pair.leaf_supported if layer==LEAF else pair.family_supported)]
    counts=Counter(pair.label_at(layer) for pair in eligible)
    return [{'left':left,'right':right,'count':count} for (left,right),count in sorted(counts.items())]
