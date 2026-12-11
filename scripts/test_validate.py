"""Regression tests for the marketplace's Claude-only beta exception."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from sync import build
from validate import validate


class RemoteBetaTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.claude = {'name': 'test', 'plugins': []}
        self.codex = {'name': 'test', 'plugins': []}
        self.beta = {
            'name': 'sdd-workflow-beta',
            'defaultEnabled': False,
            'source': {
                'source': 'github', 'repo': 'tarrgor/sdd-workflow-skills',
                'ref': 'issue/16-mdbase-knowledge-bridge',
            },
        }

    def check(self):
        for path, data in (
            ('.claude-plugin/marketplace.json', self.claude),
            ('.agents/plugins/marketplace.json', self.codex),
            ('sources.json', {'plugins': []}),
        ):
            f = self.root / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(data), encoding='utf-8')
        return validate(self.root)

    def test_explicit_remote_claude_beta(self):
        self.claude['plugins'] = [self.beta]
        self.assertEqual(self.check(), [])

    def test_remote_codex_does_not_get_exception(self):
        self.codex['plugins'] = [self.beta]
        self.assertEqual(len(self.check()), 1)
        self.assertIn('codex catalog', self.check()[0])

    def test_other_remote_claude_entries_are_rejected(self):
        for field, value in (
            ('name', 'sdd-workflow'), ('defaultEnabled', True),
            ('defaultEnabled', None), ('ref', None), ('ref', 'HEAD'),
            ('ref', 'bad..ref'), ('repo', 'https://example.com/a/b'),
            ('source', 'url'), ('sha', 'f' * 40),
        ):
            with self.subTest(field=field, value=value):
                entry = deepcopy(self.beta)
                dest = entry if field in ('name', 'defaultEnabled') else entry['source']
                if value is None:
                    dest.pop(field)
                else:
                    dest[field] = value
                self.claude['plugins'] = [entry]
                self.assertEqual(len(self.check()), 1)

    def test_local_entries_still_need_manifest(self):
        self.claude['plugins'] = [{'name': 'stable', 'source': './plugins/stable'}]
        self.assertIn('plugin.json missing', self.check()[0])

    def test_sync_generates_only_the_claude_beta_listing(self):
        sources = {'plugins': [], 'claudeBeta': [self.beta]}
        (self.root / 'sources.json').write_text(json.dumps(sources), encoding='utf-8')
        build(self.root, sources)
        claude = json.loads((self.root / '.claude-plugin/marketplace.json').read_text())
        codex = json.loads((self.root / '.agents/plugins/marketplace.json').read_text())
        self.assertEqual(claude['plugins'], [self.beta])
        self.assertEqual(codex['plugins'], [])
        self.assertFalse((self.root / 'plugins').exists())
        self.assertEqual(validate(self.root), [])
