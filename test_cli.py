import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).parent


class Cli(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'example/campaign.json').read_text())

    def run_snapshot(self, code):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'input.json'
            p.write_text(json.dumps(self.data), encoding='utf-8')
            result = subprocess.run([sys.executable, str(ROOT / 'audit.py'), str(p)],
                                    text=True, capture_output=True)
        self.assertEqual(result.returncode, code, result.stderr)
        return json.loads(result.stdout) if code != 2 else result.stderr

    def test_demo(self):
        data = self.run_snapshot(1)
        self.assertEqual(data['gaps'], 2)
        print_gap, web_gap = (x for x in data['intervals'] if x['status'] == 'gap')
        self.assertEqual(print_gap['observations'][0]['reason'], 'missing_evidence')
        self.assertEqual((web_gap['start'], web_gap['end']), ('2026-12-09', '2026-12-09'))
        self.assertEqual(web_gap['observations'], [])

    def test_as_of_uses_revision_one(self):
        self.data['as_of'] = '2026-11-20'
        self.data['uses'][0]['channels'] = ['web']
        row, = self.run_snapshot(0)['intervals']
        self.assertEqual(row['evidence'][0]['revision'], 1)

    def test_adjacent_permissions(self):
        self.data['uses'][0]['channels'] = ['web']
        self.data['permissions'][2]['start'] = '2026-12-09'
        self.assertEqual(len(self.run_snapshot(0)['intervals']), 2)

    def test_different_revision(self):
        self.data['uses'][0]['asset_revision'] = 'crop-v3'
        self.assertEqual(self.run_snapshot(1)['intervals'][0]['observations'][0]['reason'],
                         'different_asset_revision')

    def test_withdrawn(self):
        self.data['permissions'][1]['status'] = 'withdrawn'
        rows = self.run_snapshot(1)['intervals']
        self.assertEqual(rows[1]['observations'][0]['reason'], 'withdrawn_permission')

    def test_territory_cannot_inherit(self):
        self.data['uses'][0]['territories'].append('NZ')
        intervals = self.run_snapshot(1)['intervals']
        rows = [x for x in intervals if x['territory'] == 'NZ']
        self.assertEqual([x['status'] for x in rows], ['gap', 'gap'])

    def test_duplicate_revision(self):
        self.data['permissions'].append(self.data['permissions'][0])
        self.assertIn('duplicate revision', self.run_snapshot(2))

    def test_reversed_window(self):
        self.data['uses'][0]['end'] = '2026-12-01'
        self.assertIn('start follows end', self.run_snapshot(2))

    def test_max_date_no_overflow(self):
        self.data['uses'][0]['end'] = '9999-12-31'
        self.assertEqual(self.run_snapshot(1)['intervals'][-1]['end'], '9999-12-31')

    def test_order_independent(self):
        baseline = self.run_snapshot(1)
        self.data['permissions'].reverse()
        self.assertEqual(baseline, self.run_snapshot(1))


if __name__ == '__main__':
    unittest.main()
