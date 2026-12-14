"""Exercise publication using only disposable repositories and invented commits."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
TAG = 'libs/lsms-0.19.0-cfedemands-0.11.1'


def git(repo, *args):
    return subprocess.check_output(['git', *args], cwd=repo, text=True).strip()


def run(repo, *args, error=None):
    result = subprocess.run(['make', 'release-current', *args], cwd=repo,
                            text=True, capture_output=True)
    if error:
        assert result.returncode and error in result.stderr, result.stderr
    else:
        assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.fixture
def repos(tmp_path, monkeypatch):
    for key in os.environ.copy():
        if key.startswith('GIT_') or key in ('PUBLIC_REMOTE', 'MAKEFLAGS', 'MAKEOVERRIDES'):
            monkeypatch.delenv(key)
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    repo, remote = tmp_path / 'mirror', tmp_path / 'public.git'
    git(tmp_path, 'init', '-q', '-b', 'current', str(repo))
    git(tmp_path, 'init', '-q', '--bare', str(remote))
    git(repo, 'config', 'user.name', 'Release Test')
    git(repo, 'config', 'user.email', 'test@example.org')
    git(repo, 'commit', '--allow-empty', '-qm', 'Private history')
    (repo / 'scripts').mkdir()
    for path in ('Makefile', 'scripts/release_current.py'):
        shutil.copy(ROOT / path, repo / path)
    (repo / 'README.md').write_text('Original guide\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'Private source')
    for branch, cert in [('master', 'published-v1'), ('results', 'published-v1-results')]:
        root = git(repo, 'commit-tree', 'HEAD^{tree}', '-m', branch)
        git(repo, 'tag', '-a', cert, root, '-m', cert)
        git(repo, 'push', '-q', str(remote), root + ':refs/heads/' + branch)
    (repo / 'README.md').write_text('Landing page\n')
    git(repo, 'add', 'README.md')
    results = git(repo, 'commit-tree', git(repo, 'write-tree'),
                  '-p', 'published-v1-results^{commit}', '-m', 'Results guide')
    git(repo, 'branch', 'results', results)
    (repo / 'requirements-current.txt').write_text('lsms_library==0.19.0\nCFEDemands==0.11.1\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'Tested refresh')
    git(repo, 'tag', '-a', TAG, '-m', TAG)
    (repo / 'README.md').write_text('Current guide\n')
    git(repo, 'commit', '-qam', 'Source guide')
    git(repo, 'remote', 'add', 'public', str(remote))
    return repo, remote


def test_dry_run_and_publication(repos, monkeypatch):
    repo, remote = repos
    before = git(repo, 'show-ref')
    baseline = git(remote, 'show-ref')
    monkeypatch.setenv('PUBLISH', '1')
    preview = run(repo)
    assert 'Dry run' in preview and 'Offline' not in preview
    assert git(remote, 'show-ref') == baseline
    assert git(repo, 'show-ref') == before

    run(repo, 'PUBLISH=1')
    assert git(remote, 'rev-parse', 'master') == git(repo, 'rev-parse', 'published-v1^{}')
    for ref in ('results', 'published-v1', 'published-v1-results'):
        assert git(remote, 'rev-parse', ref) == git(repo, 'rev-parse', ref)
    assert git(remote, 'cat-file', '-t', TAG) == 'tag'
    assert git(remote, 'rev-parse', TAG + '^') == git(remote, 'rev-parse', 'master')
    assert git(remote, 'rev-parse', 'current^') == git(remote, 'rev-parse', TAG + '^{}')
    for ref in (TAG, 'current'):
        assert git(remote, 'rev-parse', ref + '^{tree}') == git(repo, 'rev-parse', ref + '^{tree}')
    private = set(git(repo, 'rev-list', 'current').splitlines())
    assert private.isdisjoint(git(remote, 'rev-list', '--all').splitlines())
    assert git(repo, 'show-ref') == before
    published = git(remote, 'show-ref')
    run(repo, 'PUBLISH=1')
    assert git(remote, 'show-ref') == published


def test_next_refresh(repos):
    repo, remote = repos
    run(repo, 'PUBLISH=1')
    old = git(remote, 'rev-parse', 'current')
    (repo / 'requirements-current.txt').write_text('lsms_library==0.20.0\nCFEDemands==0.11.1\n')
    git(repo, 'commit', '-qam', 'Next refresh')
    tag = TAG.replace('0.19', '0.20')
    git(repo, 'tag', '-a', tag, '-m', tag)
    run(repo, 'PUBLISH=1')
    assert git(remote, 'rev-parse', 'current^') == old
    assert git(remote, 'rev-parse', 'current') == git(remote, 'rev-parse', tag + '^{}')


def test_offline_preview(repos):
    repo, remote = repos
    git(repo, 'remote', 'remove', 'public')
    assert 'Offline preview' in run(repo)
    run(repo, 'PUBLISH=1', error='requires a public remote')
    assert 'Offline' not in run(repo, 'PUBLIC_REMOTE=' + str(remote))


@pytest.mark.parametrize('file', ['model.py', 'Makefile'])
def test_untested_changes(repos, file):
    repo, remote = repos
    baseline = git(remote, 'show-ref')
    path = repo / file
    with path.open('a') as stream:
        stream.write('SEED=123\n')
    run(repo, 'PUBLISH=1', error='Commit changes')
    git(repo, 'add', file)
    git(repo, 'commit', '-qm', 'Change analysis')
    run(repo, 'PUBLISH=1', error='since the tested tag')
    assert git(remote, 'show-ref') == baseline


def test_unexpected_results_files(repos):
    repo, remote = repos
    baseline = git(remote, 'show-ref')
    tip = git(repo, 'commit-tree', 'HEAD^{tree}', '-p', 'results', '-m', 'Extra files')
    git(repo, 'update-ref', 'refs/heads/results', tip)
    run(repo, 'PUBLISH=1', error='Only README.md')
    assert git(remote, 'show-ref') == baseline


def test_conflicting_certificate(repos):
    repo, remote = repos
    git(remote, 'tag', 'published-v1', 'results')
    baseline = git(remote, 'show-ref')
    run(repo, 'PUBLISH=1', error='Refusing to replace')
    assert git(remote, 'show-ref') == baseline


def test_refuses_partial_publication(repos):
    repo, remote = repos
    git(remote, 'config', 'receive.advertiseAtomic', 'false')
    baseline = git(remote, 'show-ref')
    run(repo, 'PUBLISH=1', error='atomic')
    assert git(remote, 'show-ref') == baseline


def test_independent_public_edit(repos):
    repo, remote = repos
    run(repo, 'PUBLISH=1')
    edit = git(remote, '-c', 'user.name=Editor', '-c', 'user.email=editor@example.org',
               'commit-tree',
               git(remote, 'hash-object', '-w', '-t', 'tree', '/dev/null'),
               '-p', 'current', '-m', 'Independent changes')
    git(remote, 'update-ref', 'refs/heads/current', edit)
    baseline = git(remote, 'show-ref')
    run(repo, 'PUBLISH=1', error='changes absent')
    assert git(remote, 'show-ref') == baseline
