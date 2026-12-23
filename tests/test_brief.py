"""Keep the pre-design task separate from a producer's edited plan."""
import sys, unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from studio import tie_brief
class FrozenObligations(unittest.TestCase):
    def setUp(self):
        self.rows={'A':[dict(id='a',question='由谁判断？',expected='由业务负责人判断',refs=['p3'])],
                   'B':[dict(id='b',question='由谁记录？',expected='由值班员记录',refs=['p7'])]}
        self.p={'page':'AB','parts':['A','B'],'freeze':'original','questions':deepcopy(self.rows['A']+self.rows['B'])}
    def test_joint_task(self):
        self.p['questions'][0].update(groups=['role'],tokens=['判断'])
        self.assertEqual(2,tie_brief(self.p,self.rows))
    def test_drop_a_question(self):
        self.p['questions'].pop()
        with self.assertRaises(ValueError):tie_brief(self.p,self.rows)
    def test_source_swap(self):
        self.p['questions'][0]['refs']=['p7']
        with self.assertRaises(ValueError):tie_brief(self.p,self.rows)
    def test_substitute_answer_key(self):
        self.p['questions'][0]['expected']='换成简易答案'
        with self.assertRaises(ValueError):tie_brief(self.p,self.rows)
    def test_swapped_document(self):
        with self.assertRaises(ValueError):tie_brief(self.p,dict(self.p,freeze='foreign'))

if __name__=='__main__':unittest.main()
