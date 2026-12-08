"""Offline photo permission evidence checks."""
import argparse
from datetime import date
import json
from pathlib import Path
import sys


def unique(rows, key):
    values = {}
    for row in rows:
        val = ident(row[key])
        if val in values:
            raise ValueError(f'duplicate {key}: {val}')
        values[val] = row
    return values


def ident(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('expected a nonempty string')
    return value


def day(value):
    parsed = date.fromisoformat(ident(value))
    if parsed.isoformat() != value:
        raise ValueError(f'expected YYYY-MM-DD: {value}')
    return parsed.toordinal()


def window(row):
    a, b = map(day, (row['start'], row['end']))
    if a > b:
        raise ValueError('start follows end')
    return a, b


def distinct(values):
    if not isinstance(values, list):
        raise ValueError('expected a list of strings')
    checked = {ident(x) for x in values}
    if not checked or len(checked) != len(values):
        raise ValueError('expected a nonempty list without duplicates')
    return checked


def check(data):
    as_of = day(data['as_of'])
    uses = unique(data['uses'], 'id')
    revisions = {}
    for g in data['permissions']:
        permission, rev = ident(g['id']), g['revision']
        if type(rev) is not int or rev < 1:
            raise ValueError('revision must be a positive integer')
        if rev in revisions.setdefault(permission, {}):
            raise ValueError(f'duplicate revision: {permission}/{rev}')
        if g['status'] not in ('active', 'withdrawn'):
            raise ValueError('status must be active or withdrawn')
        parsed = dict(g, recorded_day=day(g['recorded']), span=window(g),
                      channels=distinct(g['channels']), territories=distinct(g['territories']))
        for key in ('asset', 'asset_revision'):
            ident(g[key])
        evidence = g.get('evidence')
        if evidence is not None:
            ident(evidence)
        revisions[permission][rev] = parsed
    latest = []
    for perm in revisions.values():
        ordered = [x for _, x in sorted(perm.items())]
        if any(a['recorded_day'] > b['recorded_day'] for a, b in zip(ordered, ordered[1:])):
            raise ValueError('revision dates must not go backwards')
        observed = [x for x in ordered if x['recorded_day'] <= as_of]
        if observed:
            latest.append(observed[-1])
    results = []
    for uid, u in sorted(uses.items()):
        start, end = window(u)
        for key in ('asset', 'asset_revision'):
            ident(u[key])
        for channel in sorted(distinct(u['channels'])):
            for territory in sorted(distinct(u['territories'])):
                bounds = {start, end + 1}
                intervals = []
                for g in latest:
                    if g['asset'] != u['asset'] or channel not in g['channels'] or territory not in g['territories']:
                        continue
                    a, b = max(start, g['span'][0]), min(end, g['span'][1])
                    if a > b:
                        continue
                    if g['asset_revision'] != u['asset_revision']:
                        flag = 'different_asset_revision'
                    elif g['status'] == 'withdrawn':
                        flag = 'withdrawn_permission'
                    elif not g.get('evidence'):
                        flag = 'missing_evidence'
                    else:
                        flag = 'documented'
                    bounds.update((a, b + 1))
                    intervals.append((a, b, flag, g['id'], g['revision'], g.get('evidence')))
                cut = sorted(bounds)
                rows = []
                for a, b in zip(cut, cut[1:]):
                    applicable = [(flag, pid, rev, ev) for lo, hi, flag, pid, rev, ev in intervals if lo <= a <= hi]
                    good = [dict(permission=pid, revision=rev, evidence=ev)
                            for flag, pid, rev, ev in sorted(applicable) if flag == 'documented']
                    blockers = [dict(permission=pid, revision=rev, reason=flag)
                                for flag, pid, rev, ev in sorted(applicable) if flag != 'documented']
                    row = dict(use=uid, channel=channel, territory=territory,
                               start=date.fromordinal(a).isoformat(), end=date.fromordinal(b - 1).isoformat(),
                               status='documented' if good else 'gap', evidence=good, observations=blockers)
                    if rows and all(row[k] == rows[-1][k] for k in row if k not in ('start', 'end')):
                        rows[-1]['end'] = row['end']
                    else:
                        rows.append(row)
                results.extend(rows)
    return {'as_of': data['as_of'], 'gaps': sum(x['status'] == 'gap' for x in results), 'intervals': results}


def no_duplicates(pairs):
    out = {}
    for name, value in pairs:
        if name in out:
            raise ValueError(f'duplicate JSON key: {name}')
        out[name] = value
    return out


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('snapshot', type=Path)
    args = cli.parse_args()
    try:
        data = json.loads(args.snapshot.read_text(encoding='utf-8'), object_pairs_hook=no_duplicates)
        report = check(data)
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as e:
        print(f'invalid snapshot: {e}', file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 1 if report['gaps'] else 0


if __name__ == '__main__':
    sys.exit(main())
