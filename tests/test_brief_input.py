"""Safety and fidelity checks for the coordinate-free input mode."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from brief_input import normalize


def page(**kw):
    return normalize({'title':'发货与结算共用同一份验收证明', 'center':'验收证明',
                      'items':['发货核验', '款项结算'], **kw})


class Input(unittest.TestCase):
    def test_cn(self):
        raw = {'类型':'auto', '标题':'交付团队与 Agent 围绕验收结果分工', '主关系':'多主体共同实现业务结果',
               '导语':'客户 主动验收， AI OS 提供初步核对。', '中心对象':'验收结果',
               '参与主体':[{'对象':'人员', '职责':'跨部门协同', '说明':'确认客户签字', '图标':'access'},
                           {'对象':'Agent', '职责':'Agent核对合同', '插图':'agent'}],
               '共同约束':'明确权责：验收决定需人工确认',
               '数据':[['12天', '项目实际耗时'], {'值':'18天', '口径':'项目计划耗时'}],
               '案例':{'标题':'试点区域', '原状':'纸质表单', '现状':'电子档案',
                     '分工':[{'角色':'审计', '任务':'读取变更记录'}], '指标':['查阅耗时', '5分钟'],
                     '限定':'单次记录，未披露均值'},
               '底座':['定期复盘：每周检查异常材料', {'标题':'档案质量', '说明':'补齐双方签字'}],
               '保留':['18天', '单次记录'], '附属关系':['改造前后对照', '共同实施条件']}
        snap = deepcopy(raw)
        p = normalize(raw)
        self.assertEqual(raw, snap)
        self.assertEqual(p['kind'], 'brief')
        self.assertEqual(p['mode'], 'hub')
        self.assertEqual(p['lead'], '客户主动验收，AI OS提供初步核对。')
        self.assertEqual(p['title'], '交付团队与Agent围绕验收结果分工')
        self.assertEqual(p['items'][0]['title'], '人员跨部门协同')
        self.assertEqual(p['items'][0]['icon'], 'collaboration')
        self.assertEqual(p['items'][1]['title'], 'Agent核对合同')
        self.assertEqual(p['items'][1]['art'], 'agent')
        self.assertEqual(p['constraint'], dict(title='明确权责',detail='验收决定需人工确认', icon='access'))
        self.assertEqual(p['stats'][1], dict(value='18天', label='项目计划耗时'))
        self.assertEqual(p['case']['rows'], [['审计','读取变更记录']])
        self.assertEqual(p['case']['metric'], ['查阅耗时', '5分钟'])
        self.assertEqual(p['foundation'][0]['icon'], 'review')
        self.assertIn('权责与协同', p['edits'][0])
        self.assertEqual(p['foot'], '')

    def test_modes(self):
        for mode in ('hub','converge','spread','compare','layers','support','change'):
            with self.subTest(mode=mode):
                self.assertEqual(page(mode=mode)['mode'], mode)
        self.assertEqual(page(relation='分流',items=['无需签字：通知发货','需签字：转财务复核'])['mode'], 'branch')
        p = page(mode='formula', items=[{'title':'收入','value':'20万元'},
                                       {'title':'开支','value':'15万元','op':'-'}])
        self.assertEqual(p['items'][1]['op'],'−')
        self.assertEqual(p['items'][0]['op'],'')
        self.assertEqual(page(items=['订单'])['mode'], 'hub')
        self.assertEqual(page(constraint={'title':'协同', 'icon':'access'})['constraint']['icon'],'collaboration')
        self.assertEqual(page(case={'title':'方案', 'metric':{'标题':'经营成本','值':'10万元'}})['case']['metric'],
                         ['经营成本','10万元'])

    def test_deduplicate_and_preserve(self):
        p = page(lead='发货与结算共用同一份验收证明。两部门均须核对签字。',
                 centerDetail='验收证明。', items=[dict(title='核验', detail='核验：检查签字。检查签字。'),
                 dict(title='合格率90%', detail='合格率九成。')], stats=[['90%','合格品占九成'],['18%','18%的受访者选择线上复核']])
        self.assertEqual(p['lead'], '两部门均须核对签字。')
        self.assertFalse(p['centerDetail'])
        self.assertEqual(p['items'][0]['detail'], '检查签字。')
        self.assertEqual(p['items'][1]['detail'], '')
        self.assertEqual([s['label'] for s in p['stats']], ['合格品','受访者选择线上复核'])
        self.assertEqual(len(p['edits']), 6)
        self.assertEqual(page(stats=[['90%','合格品占九成']], keep=['合格品占九成'])['stats'][0]['label'], '合格品占九成')
        self.assertEqual(page(items=[dict(title='90%',detail='占九成。')])['items'][0]['detail'], '')
        self.assertEqual(page(items=[dict(title='90%',detail='占九成。')],keep=['九成'])['items'][0]['detail'], '占九成。')
        for detail in ['合格率约九成', '合格率至少90%', '合格率90%以上', '合格率80%–90%', '准时率九成', '不合格率90%']:
            self.assertEqual(page(items=[{'title':'合格率90%','detail':detail}])['items'][0]['detail'], detail)
        for label in ['合格率约为九成', '合格率约90%', '合格率至少90%', '合格率低于九成', '30%–90%', '90%以上']:
            self.assertEqual(page(stats=[['90%', label]])['stats'][0]['label'], label)

    def test_equivalent_word_order_is_not_a_license_to_drop_scope(self):
        for same in ('由总部复核异常订单。', '异常订单由总部复核。', '总部复核异常订单，由现场决定是否挂起。'):
            row = page(items=[dict(title='总部复核异常订单',detail=same)])['items'][0]
            self.assertEqual(row['detail'], same if '现场' in same else '')
        for actual in ('总部可复核异常订单。','异常订单由区域复核。','总部复核异常订单，但不负责批准。'):
            self.assertEqual(page(items=[dict(title='总部复核异常订单',detail=actual)])['items'][0]['detail'], actual)
        p = page(items=[dict(title='总部复核异常订单',detail='总部复核异常订单，区域团队保留批准权')])
        self.assertEqual(p['items'][0]['detail'],'区域团队保留批准权')

    def test_sources(self):
        p = page(sources=[dict(use='调查',id='A',pages='3、11-12、17'),
                          ['调查','B',[2,'4至5']], ['观察','C',18]], foot='案例为匿名口径',
                 refs=['pg2','pg3'])
        self.assertEqual(p['foot'],'调查 A(3、11–12、17)、B(2、4–5)　观察 C(18)　案例为匿名口径')
        self.assertEqual(p['refs'],['pg2','pg3'])
        for n in ('1–0','未提供','4至2',0,True,'1、',[], ['P3','P0'],{'p':1}):
            with self.assertRaisesRegex(ValueError,'sources'):
                page(sources=[['出处','A',n]])
        for d in [dict(sources=[['','A',3]]),dict(foot='页码见正文旁标注'),dict(refs=['k','k']),
                  dict(refs=[1]),dict(sources=[{'use':'甲','id':'文献','page':6}]), dict(附属关系=['共同实施条件'])]:
            with self.assertRaises(ValueError):
                page(**d)

    def test_no_unknown_or_incomplete_fields(self):
        for kw in [dict(mode='free'),dict(title=' '),dict(center=1),dict(items=[]),dict(items=['项']*7),
                   dict(mode='change',items=['一','二','三']),dict(items=[dict(title='协同',icon='lock')]),
                   dict(items=[dict(title='权限',art='agent',icon='access')]), dict(icons=[]),
                   dict(mode='branch'), dict(mode='compare',items=['项']),dict(标题='重名'),
                   dict(mode='formula'),dict(mode='formula', items=[dict(title='a',value=1),dict(title='b',value=2)]),
                   dict(case={'title':'例证','before':'旧'}),dict(case={'title':'例证','metric':['耗时']}),
                   dict(case={'title':'例证','rows':[['主管']]}),dict(stats=[['90%','90%']]),
                   dict(stats=[{'value':'12%','label':'涨幅','extra':'待删除'}]),dict(stats=[['10%','涨幅']]*6),
                   dict(items=[dict(title='方案',value='未展示')]),dict(items=[{'title':'方案','art':'unknown'}]),
                   dict(foundation=[dict(title='条件',x=1)]),dict(keep=['']),dict(edits=['通过审查'])]:
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                page(**kw)


if __name__ == '__main__':
    unittest.main()
