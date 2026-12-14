"""Preview or publish only the public snapshots of a tested library refresh."""

import argparse
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

MASTER = 'refs/heads/master'
CURRENT = 'refs/heads/current'
RESULTS = 'refs/heads/results'
SOURCE = 'refs/tags/published-v1'
OUTPUTS = 'refs/tags/published-v1-results'


def git(*args, cwd=None, **env):
    return subprocess.check_output(
        ['git', '--no-replace-objects', *args], cwd=cwd, text=True,
        env={**os.environ, **env},
    ).strip()


def require(condition, message):
    if not condition:
        raise SystemExit('release-current: ' + message)


def release_tag():
    pins = Path('requirements-current.txt').read_text().splitlines()

    def version(package):
        matches = [line.split('==', 1)[1] for line in pins
                   if line.lower().startswith(package + '==')]
        require(len(matches) == 1 and re.fullmatch(r'[0-9][a-zA-Z0-9.]*', matches[0]),
                f'Expected one exact version for {package}')
        return matches[0]

    return f"libs/lsms-{version('lsms_library')}-cfedemands-{version('cfedemands')}"


def annotated(ref):
    require(git('cat-file', '-t', ref) == 'tag', f'Expected annotated tag {ref}')
    target = git('rev-parse', ref + '^{commit}')
    require(git('cat-file', 'tag', ref).splitlines()[0] == 'object ' + target,
            f'{ref} must point directly to a commit')
    return target


def check_results(base, tip):
    # Checking only the final diff could publish intermediate files or a merge.
    while tip != base:
        parents = git('show', '-s', '--format=%P', tip).split()
        require(len(parents) == 1, 'Expected linear results history from published-v1-results')
        parent, = parents
        require(git('diff', '--name-only', parent, tip, '--') == 'README.md',
                'Only README.md may change on results')
        tip = parent


def release(stage, remote, publish):
    require(not publish or remote, 'Publishing requires a public remote or PUBLIC_REMOTE URL')
    require(git('symbolic-ref', 'HEAD') == CURRENT, 'Run from the current branch')
    require(not git('status', '--porcelain'), 'Commit changes before preparing a release')
    tip = git('rev-parse', CURRENT)
    results = git('rev-parse', RESULTS)
    source, outputs = annotated(SOURCE), annotated(OUTPUTS)
    require(not git('show', '-s', '--format=%P', source),
            'The certified source must be a public root snapshot')
    name = release_tag()
    tag = 'refs/tags/' + name
    tested = annotated(tag)
    require(git('merge-base', tested, tip) == tested, f'{name} is not on current')
    changes = git('diff', '--name-only', tested, tip, '--').splitlines()
    allowed = {'README.org', 'README.md', 'Makefile', 'scripts/release_current.py',
               'tests/test_release_current.py'}
    require(set(changes) <= allowed, 'Analysis changes since the tested tag need a new refresh')
    if 'Makefile' in changes:
        def build_rules(commit):
            text = git('show', commit + ':Makefile')
            before, _, section = text.partition('# * Release snapshot')
            return ([line for line in before.splitlines() if not line.startswith('#')],
                    section.partition('README.md: README.org')[2])

        require(build_rules(tested) == build_rules(tip),
                'Build rules changed since the tested tag')
    check_results(outputs, results)

    # The staging repo borrows objects read-only. Its refs, tag namespace and
    # newly created objects disappear on exit. Never push the private tip or tag.
    git('init', '--bare', '--quiet', str(stage))
    objects = git('rev-parse', '--path-format=absolute', '--git-path', 'objects')
    (stage / 'objects/info/alternates').write_text(objects + '\n')

    def public(*args, **env):
        return git(*args, cwd=stage, **env)

    refs = {}
    if remote:
        if Path(remote).exists():
            remote = str(Path(remote).resolve())
        wanted = [MASTER, CURRENT, RESULTS, SOURCE, OUTPUTS, tag]
        advertised = public('ls-remote', '--refs', '--', remote, *wanted)
        for line in advertised.splitlines():
            oid, ref = line.split()
            if ref in wanted:
                refs[ref] = oid
        require(refs.get(MASTER) == source and RESULTS in refs,
                'Expected the certified public master and an existing results branch')
        public('fetch', '--quiet', '--no-tags', '--no-recurse-submodules', '--', remote,
               *(f'{ref}:{ref}' for ref in refs))
        for ref, oid in refs.items():
            require(public('rev-parse', ref) == oid, 'Public refs changed during preview')
        require(public('merge-base', outputs, refs[RESULTS]) == outputs,
                'Public results must descend from published-v1-results')
        require(public('merge-base', refs[RESULTS], results) == refs[RESULTS],
                'Public results is not an ancestor of the proposed README update')
    for ref in (SOURCE, OUTPUTS):
        require(ref not in refs or refs[ref] == git('rev-parse', ref),
                f'Refusing to replace {ref}')

    # Use the operator's Git identity and stable source dates for reproducible previews.
    for field in ('user.name', 'user.email'):
        public('config', field, git('config', '--get', field))

    def tree(commit):
        return public('rev-parse', commit + '^{tree}')

    def snapshot(commit, parent, subject):
        date = git('show', '-s', '--format=%cI', commit)
        return public('commit-tree', tree(commit), '-p', parent, '-m', subject,
                      GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)

    parent = refs.get(CURRENT, source)
    require(public('merge-base', source, parent) == source,
            'Public current does not descend from published-v1')
    if tag in refs:
        require(CURRENT in refs and public('cat-file', '-t', tag) == 'tag',
                'Expected a public annotated refresh tag on current')
        tagged = public('rev-parse', tag + '^{commit}')
        require(tree(tagged) == tree(tested) and public('merge-base', tagged, parent) == tagged,
                f'Conflicting public tag {name}')
    else:
        tagged = snapshot(tested, parent, 'Library refresh ' + name)
        date = git('show', '-s', '--format=%cI', tested)
        public('tag', '-a', name, tagged, '-m', 'Library refresh ' + name,
               GIT_COMMITTER_DATE=date)

    # A repeat publication may add documentation, but must never rewind a newer
    # refresh or silently discard an independent edit on the public branch.
    if CURRENT in refs:
        history = f'{tested}..{tip}' if tag in refs else tip
        known = {tree(tested), *git('log', '--format=%T', history).splitlines()}
        require(tree(parent) in known, 'Public current has changes absent from this refresh')
    base = parent if tag in refs else tagged
    head = base if tree(base) == tree(tip) else snapshot(tip, base, 'Release guide and tooling')
    plan = {CURRENT: head, RESULTS: results, SOURCE: git('rev-parse', SOURCE),
            OUTPUTS: git('rev-parse', OUTPUTS), tag: public('rev-parse', tag)}
    print('Publishing' if publish else 'Dry run', name, flush=True)
    print(f'  master unchanged at {source[:12]}')
    for ref, oid in plan.items():
        old = refs.get(ref, '')
        action = 'unchanged' if oid == old else f'{old[:12]} -> {oid[:12]}' if old else oid[:12]
        print(f'  {ref}  {action}')
    print(f'  tested tree {tree(tagged)}; branch tree {tree(head)}', flush=True)
    if not remote:
        print('Offline preview using the certified baselines. No remote checked.')
        return
    args = [] if publish else ['--dry-run']
    public('push', '--atomic', '--no-follow-tags', *args, '--', remote,
           *(f'{oid}:{ref}' for ref, oid in plan.items()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', action='store_true')
    options = parser.parse_args()
    try:
        with TemporaryDirectory(prefix='crs-release-') as tmp:
            release(Path(tmp), os.environ.get('PUBLIC_REMOTE'), options.publish)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f'release-current: Git failed (exit {exc.returncode})') from None
