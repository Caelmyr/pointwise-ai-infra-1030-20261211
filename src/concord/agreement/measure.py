from collections import Counter
from fractions import Fraction
from .contracts import Pair


def correlate(roles, clips, active):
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
        linked.append(Pair(key,left,right,meta['locale'],meta['length_ms']))
    return linked,pending,same_owner


def score(pairs):
    total=len(pairs)
    matches=sum(pair.matches for pair in pairs)
    left=Counter(pair.left['label'] for pair in pairs)
    right=Counter(pair.right['label'] for pair in pairs)
    if total:
        agreement=Fraction(matches,total)
        expected=Fraction(sum(left[code]*right[code] for code in left),total**2)
        kappa=(agreement-expected)/(1-expected) if expected!=1 else None
    else:
        agreement=expected=kappa=None
    total_time=sum(pair.duration for pair in pairs)
    pass_time=sum(pair.duration for pair in pairs if pair.matches)
    return {'paired':total,'same_labels':matches,'agreement':None if agreement is None else str(agreement),
            'chance':None if expected is None else str(expected),'kappa':None if kappa is None else str(kappa),
            'duration_ms':total_time,'matching_ms':pass_time,'left_counts':dict(sorted(left.items())),
            'right_counts':dict(sorted(right.items()))}


def confusion(pairs):
    counts=Counter((pair.left['label'],pair.right['label']) for pair in pairs)
    return [{'left':left,'right':right,'count':count} for (left,right),count in sorted(counts.items())]
