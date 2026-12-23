"""Arrow examples are evidence for visual choices, not executable templates."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from urllib.parse import urlparse

S = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S/'scripts'))
from catalog import search, search_arrows


class ArrowCatalog(unittest.TestCase):
    def test_provenance_and_exact_lookup(self):
        rows = search_arrows('*', 100)
        self.assertGreaterEqual(len(rows), 12)
        self.assertEqual(len({r['id'] for r in rows}),len(rows))
        self.assertGreaterEqual(len({r['source']['url'] for r in rows}), 7)
        original = json.loads((S/'assets/design-knowledge/huawei.json').read_bytes())
        hashes = {r['url']:r['sha256'] for r in original['records'] if 'sha256' in r}
        for r in rows:
            self.assertEqual(search_arrows(r['id'].lower()), [r])
            src = r['source']
            self.assertEqual(urlparse(src['url']).hostname, 'consumer.huawei.com' if r['id']=='AR-13' else 'e.huawei.com')
            self.assertRegex(src['sha256'], r'^[a-f0-9]{64}$')
            if src['url'] in hashes:
                self.assertEqual(src['sha256'], hashes[src['url']])
            self.assertTrue(1 <= r['page'] <= src['page_count'])
            self.assertTrue(all(r[k] for k in ('relations','space','observation','use','boundary')))
            if 'measurements' in r:
                self.assertEqual(src['format'], 'pptx')
                self.assertTrue(all(0 <= p <= 1 and 0 <= a <= 1
                                    for p,a in r['measurements']['opacity_stops']))

    def test_layout_variation_preserves_the_relation(self):
        for q, expected in [('交接 对齐', '短块箭头'),('交接 窄间距','短燕尾'),
                            ('交接 高差', '短弧过渡'),('汇合 多行','宽尾箭头'),
                            ('汇合 多列','跨层汇聚'),('分流 同侧','分叉箭头'),
                            ('分流 两路 错层','双弧分流'),('循环 多节点','环形接续')]:
            with self.subTest(q=q):
                rows = search_arrows(q)
                self.assertEqual(rows[0]['title'], expected)
                self.assertTrue(all(q.split()[0] in r['relations'].split() for r in rows))

    def test_no_accidental_matches_and_separate_extension(self):
        for q in ('并列 紧凑','对比','归属 灰色','无方向 两侧','装饰',''):
            self.assertEqual(search_arrows(q), [])
        row = search_arrows('返工 外围')[0]
        self.assertIn('改绘', row['title'])
        self.assertEqual(row['original_shape'], search_arrows(row['id'])[0]['title'])
        self.assertIn('上游', row['boundary'])
        for k in row['basis']:
            self.assertEqual(search_arrows(k)[0]['id'], k)

    def test_cli_is_opt_in(self):
        def command(*args):
            return json.loads(subprocess.check_output([sys.executable, str(S/'scripts/catalog.py'), *args]))
        self.assertEqual(command('CT-24','--n','1'),search('CT-24',1))
        self.assertEqual(command('--huawei','H09'),search('H09',4,True))
        rows = command('--arrows','分流，汇合','--n','4')
        self.assertEqual(rows, search_arrows('分流 汇合', 4))
        self.assertTrue(all(any(w in r['relations'].split() for r in rows)
                            for w in ('分流','汇合')))


if __name__ == '__main__':
    unittest.main()
