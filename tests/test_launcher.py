from __future__ import annotations
import contextlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

from app import cli
from app.server import app
from app.settings import ROOT

class LauncherTests(unittest.TestCase):
    def test_root_is_small_and_all_docs_are_reachable(self):
        children = {p.name for p in ROOT.iterdir() if not p.name.startswith('.')}
        for removed in ('run.bat', 'src', 'xhs', 'zhihu', '_templates', 'config/docs', 'tools', 'start.sh'):
            self.assertNotIn(removed, children)
        for required in ('install.bat', 'start.bat', 'README.md', 'LICENSE', 'requirements.txt',
                         'config', 'docs', 'app', 'tests', 'runtime', 'content'):
            self.assertIn(required, children)
        for name in ('FIRST_LOGIN', 'ARCHITECTURE', 'UPDATING', 'BATCH_PUBLISHING', 'VALIDATION'):
            self.assertTrue((ROOT / 'docs' / (name + '.md')).is_file())

    def test_bootstrap_and_serve_scripts(self):
        install_bat = (ROOT / 'install.bat').read_text(encoding='utf-8')
        start_bat = (ROOT / 'start.bat').read_text(encoding='utf-8')
        bootstrap = (ROOT / 'app' / 'bootstrap.ps1').read_text(encoding='utf-8')
        serve = (ROOT / 'app' / 'serve.ps1').read_text(encoding='utf-8')
        self.assertIn('app\\bootstrap.ps1', install_bat)
        self.assertIn('-Install', install_bat)
        self.assertIn('app\\serve.ps1', start_bat)
        for expected in ('-m venv', '-m pip install', '.installed', 'Dependencies ready.'):
            self.assertIn(expected, bootstrap)
        for expected in ('.installed', 'Get-NetTCPConnection', 'app.launch', '127.0.0.1'):
            self.assertIn(expected, serve)
        self.assertNotIn('startup-error.html', bootstrap + serve)
        self.assertNotIn('Start-Process', serve)

    def test_cli_help_is_english(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            with self.assertRaises(SystemExit) as result:
                cli.main(['--help'])
        self.assertEqual(result.exception.code, 0)
        output = stream.getvalue()
        for command in ('publish', 'sync', 'verify'):
            self.assertIn(command, output)
        self.assertNotIn('发布指定', output)

    def test_cli_preview_never_submits(self):
        mock_manager = type('Manager', (), {
            'catalog': lambda self: [{'folder': 'test', 'uid': 'abc', 'title': 'Local note', 'image_count': 1}],
            'publish': lambda self, *_: (_ for _ in ()).throw(AssertionError('must not publish'))
        })()
        with patch('app.workspace.backend', return_value=mock_manager):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = cli.main(['publish', 'test', '--platform', 'xhs'])
        self.assertEqual(code, 0)
        self.assertIn('Preview only', output.getvalue())

    def test_health_endpoint(self):
        response = TestClient(app, base_url='http://127.0.0.1:8767').get('/api/health')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['ok'])
        self.assertEqual(data['service'], 'BlogNotes')
        self.assertEqual(data['root'], str(ROOT.resolve()))
        self.assertIn('|', data['build_id'])
        self.assertEqual(len(data['ui_revision']), 12)
        self.assertIn('no-store', TestClient(app, base_url='http://127.0.0.1:8767').get('/').headers['cache-control'])

if __name__ == '__main__':
    unittest.main()
