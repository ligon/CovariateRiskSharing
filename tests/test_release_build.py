"""Check build selection without installing packages or reading survey data."""
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def dry_run(*args):
    return subprocess.run(
        ['make', '--no-print-directory', '-n', *args, 'submodules'],
        cwd=ROOT, capture_output=True, text=True,
    )


def test_default_uses_archived_submodule():
    result = dry_run()
    assert result.returncode == 0, result.stderr
    assert 'git submodule update' in result.stdout


def test_current_uses_wheel():
    result = dry_run('LIBS=current')
    assert result.returncode == 0, result.stderr
    assert 'published LSMS Library wheel' in result.stdout
    assert 'git submodule update' not in result.stdout


def test_unknown_library_mode_fails_before_build():
    result = dry_run('LIBS=curent')
    assert result.returncode != 0
    assert 'LIBS must be' in result.stderr


def test_estimator_selection_requires_current():
    assert dry_run('W_ESTIMATOR=legacy').returncode != 0
    assert dry_run('LIBS=current', 'W_ESTIMATOR=typo').returncode != 0
    assert dry_run('LIBS=current', 'W_ESTIMATOR=legacy').returncode == 0


def test_current_rejects_reusing_fit_for_other_estimator_or_version(tmp_path):
    requirements = tmp_path / 'requirements-current.txt'
    requirements.write_text('CFEDemands==0.11.1\n')

    def check(estimator):
        return subprocess.run(
            ['make', '-f', str(ROOT / 'Makefile'), 'LIBS=current',
             'W_ESTIMATOR=' + estimator, 'check-fit'],
            cwd=tmp_path, capture_output=True, text=True,
        )

    assert check('default').returncode == 0
    assert check('default').returncode == 0
    assert check('legacy').returncode != 0
    requirements.write_text('CFEDemands==0.10.0\n')
    assert check('default').returncode != 0
