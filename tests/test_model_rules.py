"""Relation checks work without fonts, a renderer, or any third-party package."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from model_rules import check


def chart(kind, *names, **kwargs):
    return dict(type=kind, items=[dict(title=t) if isinstance(t, str)
                                 else dict(title=t[0], detail=t[1]) for t in names], **kwargs)


def candidates():
    return chart('funnel', ('报名', '1,000人'), ('通过笔试', '620人'), ('实操合格', '220人'),
                 evidence={'cohort': '本月参加考核的学员', 'filters': ['笔试达到60分', '实操合格']})


class Selection(unittest.TestCase):
    def test_nested_group(self):
        self.assertIn('筛选', check(candidates()))
        example = candidates()
        example['items'][0]['detail'] = '0.1万人'
        self.assertIn('筛选', check(example))
        example.pop('evidence')
        self.assertIn('批次', check(example, '同一批参加考核的学员'))
        self.assertIn('批次', check(example, strict=False))

    def test_aliases_and_unrecognized_fields(self):
        raw = candidates()
        e = raw['evidence']
        obj = {'同批对象':e['cohort'], '筛选条件':e['filters']}
        self.assertIn('筛选', check(dict(raw, evidence=obj)))
        for invalid in (dict(obj, cohort='另一个批次'),dict(e, unrelated='typo')):
            with self.assertRaises(ValueError):
                check(dict(raw, evidence=invalid))

    def test_declining_sums_cannot_be_used_as_evidence(self):
        raw = chart('funnel', ('技术', '80%'), ('渠道', '50%'), ('运维', '10%'), intent='filter')
        for strict in (True, False):
            with self.assertRaisesRegex(ValueError, '同批'):
                check(raw, strict=strict)
            with self.assertRaisesRegex(ValueError, '同批'):
                check(raw, '同一批受访者', strict=strict)
            with self.assertRaises(ValueError):
                check(dict(raw, evidence={'cohort':'受访者', 'filters':['渠道', '运维']}), strict=strict)
            with self.assertRaisesRegex(ValueError, '未对应'):
                check(dict(raw, evidence=candidates()['evidence']), strict=strict)

    def test_prohibited_parallel_relationship(self):
        with self.assertRaisesRegex(ValueError, '平级'):
            check(dict(candidates(), intent='parallel'))
        for text in ('三个平级方向', '可以并行推进', '自由选择且不分先后'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, '平级'):
                check(dict(candidates(), intent='filter'), text)

    def test_count_arithmetic(self):
        for value, message in [('1100人', '超过'), ('-1人', '非负'), ('600套', '单位')]:
            raw = candidates()
            raw['items'][1]['detail'] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, message):
                check(raw)
        raw = candidates()
        raw['items'][1]['detail'] = '未披露'
        raw['items'][2]['detail'] = '2000人'
        with self.assertRaisesRegex(ValueError, '超过'):
            check(raw)

    def test_sample_denominators(self):
        raw = candidates()
        with self.assertRaisesRegex(ValueError, '分母'):
            check(raw, '各阶段分母不同')
        raw['evidence']['denominators'] = [1000,1000,620]
        with self.assertRaisesRegex(ValueError, '分母'):
            check(raw)
        raw['evidence']['denominators'] = [1000,1000,1000]
        for item, value in zip(raw['items'], ['100%','62%','22%']):
            item['detail'] = value
        self.assertIn('筛选', check(raw))
        raw['items'][2]['detail'] = '占上一阶段的22%'
        with self.assertRaisesRegex(ValueError, '分母'):
            check(raw)

    def test_missing_and_copied_gates(self):
        for evidence in ('同一批', {'cohort':'样本'}, {'filters':['x','y']},
                         {'cohort':'参与考核的学员','filters':['通过笔试']},
                         {'cohort':'参与考核的学员','filters':['条件1','条件2']},
                         {'cohort':'参与考核的学员','filters':['通过笔试','通过笔试']},
                         {'cohort':'参与考核的学员','filters':['通过笔试','通过资质复核']},
                         {'cohort':'参与考核的学员','filters':['通过入围审查','实操合格']}):
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                check(dict(candidates(), evidence=evidence))


class Loops(unittest.TestCase):
    def test_cycle_requires_a_return(self):
        m = chart('cycle','制定计划','完成交付','复核差错')
        for evidence in ('', '闭环', '持续循环', '结束后触发下一轮', '下一轮调整', '一次性结束，不再回传记录', '依次完成三个阶段'):
            with self.subTest(text=evidence), self.assertRaises(ValueError):
                check(dict(m, evidence=evidence))
        with self.assertRaisesRegex(ValueError, '明确无回流'):
            check(dict(m, evidence='将复核差错用于调整下一轮计划'), '流程一次性结束')
        self.assertIn('下轮', check(dict(m, evidence='将复核差错用于调整下一轮计划')))
        self.assertIn('调整', check(m, '差错分析用于修订下次交付计划'))

    def test_timing_is_not_a_return(self):
        m = chart('cycle','提交申请','补充材料','次日采购')
        with self.assertRaises(ValueError):
            check(m, '在下周完成采购')
        with self.assertRaises(ValueError):
            check(chart('feedback', '发送采购申请','复核申请'), '次日由采购方作出决定')

    def test_feedback_has_two_directions(self):
        m = chart('feedback',('供方','提供核对清单'),('需方','回传修订记录'))
        self.assertIn('返回',check(m))
        m['items'][1]['detail'] = '查阅核对清单'
        with self.assertRaisesRegex(ValueError, '真实回流'):
            check(m)
        self.assertIn('返回',check(dict(m, evidence={'feedback':'回传验收凭证'})))

    def test_multiloop_evidence_each(self):
        notes = ['试用数据用于更新下一轮试制计划', '节约所得再投入流程改造']
        base = chart('dual_flywheel','交付质量','资金节约')
        for v in ('已形成闭环', notes[:1], [notes[0]]*2, ['完成','验收']):
            with self.subTest(value=v), self.assertRaises(ValueError):
                check(dict(base, evidence={'feedback': v}))
        self.assertIn('各环', check(dict(base, evidence={'feedback':notes})))
        m = chart('flywheels','培训','质检','分拣')
        with self.assertRaises(ValueError):
            check(dict(m, evidence={'feedback':notes}))

    def test_legacy_governor(self):
        m = chart('dual_flywheel', ('成本','控制投入'), ('产量','增加有效供给'),
                  center=dict(title='共同调节',detail='权衡成本和交付，决定扩大或收紧生产范围'))
        with self.assertRaises(ValueError):
            check(m)
        with self.assertRaises(ValueError):
            check(m, strict=False)
        self.assertIn('调节',check(m,'两类影响持续累积',strict=False))

    def test_matrix_dimensions(self):
        for axes in ([],['横轴','纵轴'],['低成本','高成本'],['效益','效益']):
            with self.subTest(axes=axes), self.assertRaisesRegex(ValueError,'四象限'):
                check(chart('matrix','甲','乙','丙','丁',axes=axes))
        self.assertIn('业务轴',check(chart('matrix','甲','乙','丙','丁',axes=['单位成本','交付时效'])))
        self.assertTrue(check(chart('peers','方案甲','方案乙','方案丙')))


if __name__=='__main__':
    unittest.main()
