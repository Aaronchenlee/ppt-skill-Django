"""Cross-platform typography, testing the installed interpreter and bare Python."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]/"scripts"

class Typefaces(unittest.TestCase):
    def child(self, code, *flags):
        env = {k:v for k,v in os.environ.items() if not k.startswith("PPT_FONT_")}
        env.update(PYTHONPATH=str(SCRIPTS), PYTHONUTF8="1")
        result = subprocess.run([sys.executable, *flags, "-c", code], cwd=SCRIPTS,
                                env=env, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)

    def test_stdlib_only(self):
        self.child("""
from ink import Sheet, cfg
import layout
assert layout.report()['estimated']
assert layout.width('WWW',20) > layout.width('iii',20)
s = Sheet()
s.header('P1','演示','中文测试20%')
assert s.g[0].get('font-family').endswith(cfg['cjk'])
""", "-S")

    def test_private_fonts(self):
        self.child("""
import typefaces, os
os.environ['PATH']=''
r=typefaces.report()
assert r['ok'], r
assert r['cjk']['source'] != 'fontconfig'
f=r['cjk']
if f['source'] != 'memory':
    os.environ['PPT_FONT_CJK'] = f['path'] + '#' + str(f['index'])
    os.environ['PPT_FONT_CJK_BOLD'] = f['bold_path'] + '#' + str(f['bold_index'])
    typefaces.report.cache_clear()
    assert typefaces.report()['cjk']['source']=='file'
assert typefaces.report()['private']
import layout
from ink import Sheet
s=Sheet()
s.header('P1','演示','试点覆盖12个工厂')
assert s.g[0].get('font-family').endswith(f['family'])
assert layout.font(layout.style['cjk'],True).size==256
assert layout.width('试点≥12%',24)>95
assert ''.join(t for t,font in layout.runs('12个工厂'))=='12个工厂'
""")

    def test_no_font_installed(self):
        self.child("""
import typefaces
typefaces._system=lambda *args: ()
r=typefaces.report()
assert r['ok'] and r['private'], r
assert r['cjk']['source']=='memory'
import layout
assert layout.width('示例20%',28)>65
for t,f in layout.runs('测试18%'):
    assert f.font_variant(size=18).getlength(t)>0
try:
    layout.width(chr(0x10ffff),24)
except ValueError as e:
    assert 'U+10FFFF' in str(e)
else:
    raise AssertionError('Missing glyph accepted')
""")

    def test_no_silent_override(self):
        self.child("""
import os
os.environ['PPT_FONT_CJK']='nonexistent-dir/Missing.ttc#2'
import layout
r=layout.report()
assert not r['ok'] and r['estimated'] and 'PPT_FONT_CJK' in str(r['errors']), r
assert layout.width('预估',24)>=48
""")

if __name__=='__main__':
    unittest.main()
