"""Legacy row input must keep every condition in both projections."""
import json
from pathlib import Path
import re
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from compose import draw
from frame import guard, load, measure
from public_design import confirm_body


class RowDiagrams(unittest.TestCase):
    def render(self,page,alternate):
        svg=draw(page,1,'ict',alternate)
        root=guard(svg)
        self.assertEqual(measure(svg)[1],[])
        cells={}
        for t in root.findall('.//{*}text'):
            m=re.fullmatch(r'r(\d+)c(\d+)l(\d+)',t.get('id',''))
            if m:
                i,j,k=map(int,m.groups())
                lines=cells.setdefault((i,j),[])
                self.assertEqual(k,len(lines))
                lines.append(t.text)
        for i,row in enumerate([page['columns'],*page['rows']]):
            for j,value in enumerate(row):
                self.assertEqual(''.join(''.join(cells[i,j]).split()),''.join(value.split()))
        confirm_body(svg,[v for r in page['rows'] for v in r])
        return root

    def test_compare(self):
        for count in (1,2,4):
            page=dict(title='渠道对照',kind='compare',columns=['渠道','进度','核对条件'],
                      rows=[[f'渠道{i}',f'{i*15}%','核对成交单据'] for i in range(1,count+1)])
            for alt in (False,True):
                root=self.render(page,alt)
                self.assertFalse(root.findall('.//*[@data-flow-spec]'))
                self.assertFalse(root.findall('.//{*}line'))
                self.assertEqual(len(root.findall('.//{*}rect')),1)  # paper only
                self.assertEqual(len(root.findall('.//{*}text[.="进度"]')),count)
                self.assertEqual(len(root.findall('.//{*}text[.="核对条件"]')),count)

    def test_stage_direction_and_optional_icons(self):
        page=dict(title='评审结论决定资源投放',kind='sequence',focus=1,
                  columns=['评审环节','耗时','核查条件'],
                  rows=[['发现未满足需求','8天','只纳入已有工单和面谈记录的诉求。'],
                        ['核算新增需求与实际资源缺口是否匹配','3天','排除不可复用的研发投入，核对共享资源是否重复计算。'],
                        ['确认可交付承诺','5天','未获批的资源不得作为可交付能力。']],
                  icons=['diagnosis','tradeoff','quality'])
        for alt in (False,True):
            root=self.render(page,alt)
            axis=root.find('{*}g[@id="axis"]')
            flow=json.loads(axis.get('data-flow-spec'))
            self.assertEqual([e['axis'] for e in flow['edges']],['y' if alt else 'x']*2)
            self.assertEqual(len(axis.findall('{*}path[@data-flow-form="chevron"]')),2)
            self.assertTrue(all(len(v)>=3 for v in flow['nodes'].values()))
        for icons in (['strategy'],['quality','strategy','unknown']):
            with self.assertRaisesRegex(ValueError,'icons'):
                draw(dict(page,icons=icons),1,'ict')
        with self.assertRaises(ValueError):
            draw(dict(page,rows=page['rows'][:1],icons=None),1,'ict')

    def test_lookup_and_dense_fallback(self):
        example=load(ROOT/'assets/example.json')['pages'][1]
        dense=dict(title='查阅各项口径',kind='compare',columns=['渠道']+[f'口径{i}' for i in range(8)],
                   rows=[[f'渠道{i}']+[f'收录{i+j}项' for j in range(8)] for i in range(8)])
        for page in (dict(example,kind='matrix'),dense):
            for alt in (False,True):
                root=self.render(page,alt)
                self.assertGreater(len(root.findall('.//{*}rect')),1)
                self.assertFalse(root.findall('.//*[@data-flow-spec]'))


if __name__=='__main__':
    unittest.main()
