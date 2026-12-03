import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CHECK = Path(__file__).with_name('check_hub_policy.py')


class HubPolicyCheck(unittest.TestCase):
    def setUp(self):
        workspace = Path(os.environ.get('TMPDIR', '/tmp/Yoshi-Temp'))
        workspace.mkdir(parents=True, exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix='hub-policy-test-', dir=workspace))
        self.git('init', '-q')

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.root, check=True, capture_output=True)

    def run_check(self):
        return subprocess.run(
            [sys.executable, CHECK, '--root', self.root], capture_output=True, text=True,
        )

    def test_six_observed_findings_are_fatal_even_inside_sql(self):
        vendor = self.root / 'adminer.php'
        vendor.write_text(
            '<?php\nchmod($path, 0600); fwrite($file, $data);\n'
            'unlink($path); rename($path, $target);\n'
            '$sql = "EXEC(";\nfwrite\n($file, $data);\n'
        )
        self.git('add', 'adminer.php')
        run = self.run_check()
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertEqual(run.stderr.splitlines()[1:], [
            '  adminer.php:2: chmod()', '  adminer.php:2: fwrite()',
            '  adminer.php:3: unlink()', '  adminer.php:3: rename()',
            '  adminer.php:4: exec()', '  adminer.php:5: fwrite()',
        ])

    def test_untracked_php_is_checked_and_ignored_php_is_not(self):
        (self.root / '.gitignore').write_text('ignored.php\n')
        (self.root / 'ignored.php').write_text('<?php exec($command);\n')
        (self.root / 'adapter.php').write_text('<?php is_link($path);\n')
        clean = self.run_check()
        self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
        (self.root / 'adapter.php').write_text('<?php link($source, $target);\n')
        dirty = self.run_check()
        self.assertEqual(dirty.returncode, 1, dirty.stdout + dirty.stderr)
        self.assertIn('adapter.php:1: link()', dirty.stderr)
        self.assertNotIn('ignored.php', dirty.stderr)


if __name__ == '__main__':
    unittest.main()
