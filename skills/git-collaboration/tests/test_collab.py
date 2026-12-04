import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import collab
import multi


class Collaboration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.bare = root / 'remote.git'
        self.a = root / 'a'
        self.b = root / 'b'
        self.git(root, 'init', '--bare', '--initial-branch=main', str(self.bare))
        self.git(root, 'clone', str(self.bare), str(self.a))
        self.identity(self.a)
        (self.a / 'same.txt').write_text('one\n' + '\n'.join(str(i) for i in range(20)) + '\nlast\n')
        self.commit(self.a, 'base')
        self.git(self.a, 'push', '-u', 'origin', 'main')
        self.git(root, 'clone', str(self.bare), str(self.b))
        self.identity(self.b)
        self.g = collab.Guard(self.b)

    def git(self, repo, *args):
        return collab.cmd(['git', *args], repo).stdout.strip()

    def identity(self, repo):
        self.git(repo, 'config', 'user.name', 'Test')
        self.git(repo, 'config', 'user.email', 'test@example.invalid')

    def commit(self, repo, message):
        self.git(repo, 'add', '.')
        self.git(repo, 'commit', '-m', message)

    def remote_edit(self, name='remote.txt', value='remote\n'):
        (self.a / name).write_text(value)
        self.commit(self.a, 'remote change')
        self.git(self.a, 'push')

    def local_edit(self, name='local.txt', value='local\n'):
        (self.b / name).write_text(value)
        self.commit(self.b, 'local change')

    def apply(self, smoke='true'):
        # Scope and external npm program are tested separately on real machines.
        with patch.object(self.g, 'verify_syncr_scope'):
            return self.g.tick(True, smoke)

    def test_unchanged(self):
        self.assertEqual(self.g.tick(), 'up-to-date')

    def test_fast_forward_delegate(self):
        self.remote_edit()
        self.assertEqual(self.g.tick(), 'behind')
        real = collab.cmd
        def delegate(argv, cwd, check=True):
            if argv == ['git-syncr', '--verbose']:
                return real(['git', 'pull', '--ff-only'], cwd, check)
            return real(argv, cwd, check)
        with patch.object(collab, 'cmd', side_effect=delegate):
            self.assertEqual(self.apply(), 'synced')
        self.assertEqual((self.b / 'remote.txt').read_text(), 'remote\n')

    def test_dirty(self):
        self.remote_edit()
        (self.b / 'uncommitted').write_text('keep')
        head = self.git(self.b, 'rev-parse', 'HEAD')
        self.assertEqual(self.g.tick(True, backend='git'), 'dirty-behind')
        self.assertEqual(self.git(self.b, 'rev-parse', '@{upstream}'), self.git(self.a, 'rev-parse', 'HEAD'))
        self.assertEqual(self.git(self.b, 'rev-parse', 'HEAD'), head)
        self.assertEqual((self.b / 'uncommitted').read_text(), 'keep')
        self.assertFalse((self.b / 'remote.txt').exists())

    def test_busy(self):
        self.remote_edit()
        with self.g.lock() as ok:
            self.assertTrue(ok)
            self.assertEqual(self.g.tick(), 'busy')

    def test_merge_different_files(self):
        self.remote_edit()
        self.local_edit()
        self.assertEqual(self.g.tick(), 'mergeable')
        self.assertEqual(self.apply(), 'merged')
        self.assertEqual((self.b / 'local.txt').read_text(), 'local\n')
        self.assertEqual((self.b / 'remote.txt').read_text(), 'remote\n')
        self.assertNotEqual(self.git(self.b, 'rev-parse', 'HEAD'), self.git(self.a, 'rev-parse', 'HEAD'))

    def test_merge_same_file_different_regions(self):
        base = (self.a / 'same.txt').read_text()
        self.remote_edit('same.txt', base.replace('one\n', 'remote\n'))
        self.local_edit('same.txt', base.replace('last\n', 'local\n'))
        self.assertEqual(self.apply(), 'merged')
        result = (self.b / 'same.txt').read_text()
        self.assertTrue(result.startswith('remote\n') and result.endswith('local\n'))

    def test_conflict_deduplicated(self):
        self.remote_edit('same.txt', 'remote\n')
        self.local_edit('same.txt', 'local\n')
        stream = io.StringIO()
        head = self.git(self.b, 'rev-parse', 'HEAD')
        with contextlib.redirect_stderr(stream):
            self.assertEqual(self.g.tick(), 'conflict')
            self.assertEqual(self.g.tick(), 'conflict')
        self.assertEqual(stream.getvalue().count('merge-conflict'), 1)
        self.assertEqual(self.git(self.b, 'rev-parse', 'HEAD'), head)
        self.assertEqual((self.b / 'same.txt').read_text(), 'local\n')
        self.assertTrue(self.g.clean())

    def test_smoke_failure(self):
        self.remote_edit()
        self.local_edit()
        head = self.git(self.b, 'rev-parse', 'HEAD')
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.apply('false'), 'smoke-failed')
        self.assertEqual(self.git(self.b, 'rev-parse', 'HEAD'), head)
        self.assertEqual(self.g.tick(), 'operation-in-progress')
        self.assertTrue(self.g.report.exists())

    def test_multi_native_independent(self):
        self.remote_edit()
        c = self.b.parent / 'c'
        # A third clone at the old commit, tracking the same upstream.
        self.git(self.b.parent, 'clone', str(self.bare), str(c))
        self.git(c, 'reset', '--hard', self.git(self.b, 'rev-parse', 'HEAD'))
        entries = [(self.b, True, None), (c, True, None)]
        with self.g.lock():
            states = dict(multi.sweep(entries, True))
        self.assertEqual(states[str(self.b)], 'busy')
        self.assertEqual(states[str(c)], 'synced')
        self.assertFalse((self.b / 'remote.txt').exists())
        self.assertTrue((c / 'remote.txt').exists())

    def test_multi_default_is_read_only(self):
        self.remote_edit()
        self.assertEqual(dict(multi.sweep([(self.b, True, None)]))[str(self.b)], 'behind')
        self.assertFalse((self.b / 'remote.txt').exists())
        self.assertEqual(dict(multi.sweep([(self.b, False, None)], True))[str(self.b)], 'behind')
        self.assertEqual(dict(multi.sweep([(self.b, True, None)], True))[str(self.b)], 'synced')

    def test_multi_conflict_and_merge(self):
        self.remote_edit('same.txt', 'remote\n')
        self.local_edit('same.txt', 'local\n')
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(dict(multi.sweep([(self.b, True, 'true')], True))[str(self.b)], 'conflict')
        self.assertTrue(self.g.report.exists())
        self.assertTrue(self.g.clean())

    def test_multi_invalid_repo_diagnostic(self):
        invalid = self.b.parent / "not-a-repo"
        invalid.mkdir()
        states = dict(multi.sweep([(invalid, False, None), (self.b, False, None)]))
        self.assertIn("not a git repository", states[str(invalid)])
        self.assertEqual(states[str(self.b)], "up-to-date")

    def test_fetch_failure_recovers(self):
        self.remote_edit()
        self.git(self.b, 'remote', 'set-url', 'origin', str(self.bare) + '.missing')
        self.assertEqual(self.g.tick(), 'fetch-failed')
        self.assertFalse(self.g.report.exists())
        self.git(self.b, 'remote', 'set-url', 'origin', str(self.bare))
        self.assertEqual(self.g.tick(), 'behind')


if __name__ == '__main__':
    unittest.main()
