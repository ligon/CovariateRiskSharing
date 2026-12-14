"""Compare two build/results directories at the precision used in the paper."""
import argparse
from decimal import Decimal
from pathlib import Path
import re

import numpy as np
from PIL import Image


def cells(path):
    """Index the paper's Org tables by panel, row, column and statistic."""
    lines = [line.strip() for line in path.read_text().splitlines()
             if line.lstrip().startswith('|')]
    result = {}
    panel = 0
    for i, line in enumerate(lines):
        if line.startswith('|-'):
            continue
        label, *values = [part.strip() for part in line.strip('|').split('|')]
        # shocks_by_year also has a rule immediately above the sample size.
        if i == 0 or (not label and lines[i+1:i+2] == ['|-']):
            panel += 1
            columns = values
            row = None
            continue
        count = path.stem == 'household_characteristics' and label.isdigit()
        if label and not count:
            row = label
        if row is None or len(columns) != len(values):
            raise ValueError(f'Unexpected row in {path}: {line}')
        if count:
            result[panel, row, 'N', 'count'] = Decimal(label), 0
        statistic = 'secondary' if count or not label else 'estimate'
        for column, value in zip(columns, values):
            if value in ('---', '<NA>'):
                continue
            key = panel, row, column, statistic
            numbers = re.findall(r'[-+]?\d+(?:\.\d+)?', value)
            if len(numbers) != 1 or key in result:
                raise ValueError(f'Unexpected entry in {path}: {key} {value}')
            result[key] = Decimal(numbers[0]), value.count('*')
    if not result:
        raise ValueError(f'No numeric entries in {path}')
    return result


def table(left, right, details):
    a, b = cells(left), cells(right)
    shared = a.keys() & b.keys()
    changes = {key: abs(a[key][0] - b[key][0]) for key in shared
               if a[key][0] != b[key][0]}
    stars = sum(a[key][1] != b[key][1] for key in shared)
    print(f'{len(changes)}/{len(shared)} changed, max {max(changes.values(), default=0)}, '
          f'{stars} star changes, {len(a)-len(shared)} removed, {len(b)-len(shared)} added')
    if details:
        for key in sorted(a.keys() | b.keys()):
            if a.get(key) != b.get(key):
                print(' ', *key, a.get(key), '->', b.get(key))


def figure(left, right):
    with Image.open(left) as a, Image.open(right) as b:
        if a.size != b.size:
            print(f'{a.size} -> {b.size} pixels')
            return
        changed = np.asarray(a.convert('RGB')) != np.asarray(b.convert('RGB'))
        print(f'{changed.any(axis=2).mean():.4%} of RGB pixels differ')


def outputs(root):
    files = {f.relative_to(root) for f in root.rglob('*') if f.suffix in ('.org', '.png')}
    if not files:
        raise ValueError(f'No tables or figures in {root}')
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--details', action='store_true', help='list changed table entries')
    args = parser.parse_args()
    a, b = outputs(args.before), outputs(args.after)
    for path in sorted(a | b):
        print(path, end='  ')
        if path not in a or path not in b:
            print('added' if path in b else 'missing')
        elif path.suffix == '.org':
            table(args.before / path, args.after / path, args.details)
        else:
            figure(args.before / path, args.after / path)
    if a != b:
        raise SystemExit('Output inventories differ')


if __name__ == '__main__':
    main()
