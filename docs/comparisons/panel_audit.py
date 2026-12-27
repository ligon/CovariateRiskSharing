"""Compare Uganda interviews and their partners in two private builds.

See 2026-12-27-uganda-panel.org for definitions and examples.  The printed
attrition matrix cannot identify switches between partners.  Each directory
needs cache/Uganda/<wave>/_/sample.parquet (raw), updated_ids.json from its
wheel, and var/uganda_preferred.rgsn (trusted local fits only).
"""
import argparse
from collections import defaultdict
from itertools import combinations
import json
import os
from pathlib import Path

import pandas as pd


def crosswalk(keys, mapping):
    """Apply the within-round rename once, including unchanged numbers."""
    index = pd.MultiIndex.from_tuples(keys, names=['t', 'raw'])
    panel = pd.Series([mapping.get(t, {}).get(i, i) for t, i in index],
                      index=index, name='i')
    rows = panel.reset_index()
    if (rows.isna().any().any() or rows.eq('').any().any() or
            not index.is_unique or rows.duplicated(['t', 'i']).any()):
        raise ValueError('Missing or duplicate raw or canonical household-wave')
    return panel


def raw_index(values, panel):
    """Recover raw interviews from served IDs. Check uniqueness across markets."""
    reverse = panel.reset_index().set_index(['t', 'i']).raw
    keys = values.index.to_frame(index=False)[['t', 'i']]
    raw = reverse.reindex(pd.MultiIndex.from_frame(keys))
    keys['raw'] = raw.to_numpy()
    if keys.raw.isna().any() or keys.duplicated(['t', 'raw']).any():
        raise ValueError('Unmatched or duplicate household-wave in fit')
    return values.set_axis(pd.MultiIndex.from_frame(keys[['t', 'raw']]))


def pairs(panel):
    groups = defaultdict(list)
    for row, i in panel.items():
        groups[i].append(row)
    return {edge for group in groups.values() for edge in combinations(sorted(group), 2)}


def compare(before, after):
    """Compare partners on common interviews only, ignoring pure renames."""
    report = pd.concat([before.rename('before'), after.rename('after')], axis=1)
    report['status'] = 'common'
    report.loc[report.before.isna(), 'status'] = 'added'
    report.loc[report.after.isna(), 'status'] = 'dropped'
    common = report.loc[report.status == 'common']
    old, new = pairs(common.before), pairs(common.after)
    report['renamed'] = report.status.eq('common') & report.before.ne(report.after)
    report['changed'] = report.index.isin({row for edge in old ^ new for row in edge})
    return report, old - new, new - old


def predecessor_changes(lost, gained, values):
    """Compare two candidate predecessors in the same wave at fixed old values."""
    # The same later interview can have a replacement in several earlier rounds.
    old = {(a[0], b): a for a, b in lost}
    new = {(a[0], b): a for a, b in gained}
    waves = sorted(set(values.index.get_level_values(0)))
    rows = []
    for key in sorted(old.keys() & new.keys()):
        earlier, later = key
        row = {'adjacent': waves.index(later[0]) == waves.index(earlier) + 1}
        target = values.loc[later]
        for label, predecessor in [('old', old[key]), ('new', new[key])]:
            candidate = values.loc[predecessor]
            for field in ('market', 'Rural'):
                row[field + '_' + label] = candidate[field] == target[field]
            row['gap_' + label] = abs(candidate.w - target.w)
        rows.append(row)
    return pd.DataFrame(rows)


def load_mapping(path):
    def unique(entries):
        result = dict(entries)
        if len(result) != len(entries):
            raise ValueError('Unexpected duplicate crosswalk key')
        return result

    return json.loads(path.read_text(), object_pairs_hook=unique)


def load(root):
    import cfe

    keys = []
    for path in sorted((root / 'cache/Uganda').glob('*/_/sample.parquet')):
        rows = pd.read_parquet(path).index.to_frame(index=False)
        if not rows.t.eq(path.parts[-3]).all():
            raise ValueError('Wave cache and folder disagree')
        keys.extend(zip(rows.t, rows.i))
    if not keys:
        raise ValueError('Expected raw per-wave sample files')
    mapping = load_mapping(root / 'updated_ids.json')
    panel = crosswalk(keys, mapping)
    # Verify raw-vs-walked orientation against the actual country cache.
    sample = pd.read_parquet(root / 'cache/Uganda/var/sample.parquet')
    served = sample.index.to_frame(index=False)
    if sorted(zip(served.t, served.i)) != sorted(zip(panel.index.get_level_values('t'), panel)):
        raise ValueError('Crosswalk does not reproduce country sample')
    fit = cfe.read_pickle(str(root / 'var/uganda_preferred.rgsn'))
    w = fit.w
    demand = raw_index(w.index.get_level_values('i').to_series(index=w.index), panel)
    goods = fit.y.unstack('j').reindex(w.index)
    values = raw_index(pd.concat([fit.d.reindex(w.index), goods,
                                  ((w - w.mean()) / w.std()).rename('w')], axis=1), panel)
    values['market'] = w.index.get_level_values('m')
    return panel, demand, values


def describe(name, before, after, values=None):
    report, lost, gained = compare(before, after)
    if values is not None:
        changes = predecessor_changes(lost, gained, values)
        if not changes.empty:
            for label, rows in [('all', changes), ('adjacent', changes[changes.adjacent])]:
                print(label, 'replaced predecessors', len(rows))
                print(rows.drop(columns='adjacent').mean().to_string())
    print(name, 'old/new households, singletons, all wave pairs')
    for panel in (before, after):
        print(panel.nunique(), panel.value_counts().eq(1).sum(), len(pairs(panel)))
    print('common-sample pairs lost, gained', len(lost), len(gained))
    counts = pd.get_dummies(report.status).join(report[['renamed', 'changed']])
    print(counts.groupby(level='t').sum().to_string())
    print('total', counts.sum().to_dict())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--private-csv', type=Path, help='New local file with sensitive IDs')
    args = parser.parse_args()
    a, b, x = load(args.before)
    c, d, y = load(args.after)
    sample = describe('sample', a, c)
    demand = describe('demand', b, d, x)
    if args.private_csv:
        with open(args.private_csv, 'x', opener=lambda path, flags: os.open(path, flags, 0o600)) as out:
            sample.join(demand.add_prefix('fit_'), how='outer').to_csv(out)
    x, y = x.align(y, join='inner', axis=0)
    print('market changes', x.pop('market').ne(y.pop('market')).sum())
    print('common interviews', len(x), 'w correlation', x.w.corr(y.w),
          'w RMS', ((x.w - y.w)**2).mean()**.5)
    x, y = x.align(y, join='outer', axis=1)
    delta = (x - y).abs()
    print('counts of fields changing on common interviews')
    counts = pd.DataFrame({'lost': (x.notna() & y.isna()).sum(),
                           'gained': (x.isna() & y.notna()).sum(),
                           'changed': delta.gt(1e-9).sum(),
                           'max_abs': delta.max()})
    print(counts.loc[counts.iloc[:, :3].sum(axis=1) > 0].to_string())


if __name__ == '__main__':
    main()
