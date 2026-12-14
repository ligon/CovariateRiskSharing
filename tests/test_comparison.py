"""Check the two-panel tables, household counts and release report."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from docs.comparisons.compare_results import cells, table


ROOT = Path(__file__).resolve().parents[1]


def test_paired_panels_and_unchanged_rounding(tmp_path, capsys):
    before, after = tmp_path / 'before.org', tmp_path / 'after.org'
    before.write_text(
        '| | Floods |\n|-\n| 0 | 0.12 |\n| | (0.05) |\n\n'
        '| | Floods |\n|-\n| 0 | \\(0.12^{**}\\) |\n| | (0.06) |\n')
    after.write_text(before.read_text().replace('**', '*').replace('0.06', '0.08'))
    table(before, after, False)
    assert '1/4 changed, max 0.02, 1 star changes' in capsys.readouterr().out


def test_sample_counts_are_not_row_identifiers(tmp_path):
    data = tmp_path / 'household_characteristics.org'
    data.write_text('| | Boys |\n|-\n| Pooled | 1.52 |\n| 100 | (0.84) |\n')
    entries = cells(data)
    assert entries[1, 'Pooled', 'N', 'count'] == (100, 0)
    assert len(entries) == 3


@pytest.mark.skipif(not shutil.which('emacs'), reason='Report export needs Emacs')
@pytest.mark.parametrize('libs', ['archived', 'current'])
def test_sample_notes(libs):
    output = subprocess.check_output([
        'emacs', '--batch', '-Q', '-l', 'org-export-helpers.el',
        '--eval', """(with-temp-buffer
          (insert-file-contents "risk-sharing-results.org")
          (risk-sharing-current-notes 'latex)
          (princ (buffer-string)))"""
    ], cwd=ROOT / 'build', env=dict(os.environ, LIBS=libs, W_ESTIMATOR='legacy'),
        text=True)
    if libs == 'archived':
        assert output == (ROOT / 'build/risk-sharing-results.org').read_text()
    else:
        assert 'legacy welfare estimator' in output
        assert 'one bootstrap standard error' in output
        assert output.count('1.96 standard errors') == 2
        assert output.count('OpenStreetMap contributors') == 3
        assert output.count('reports the demand sample') == 3
        for old_count in ['22791', '5604', '9721', '3851', '28,588', '5771', '550 clusters']:
            assert old_count not in output
