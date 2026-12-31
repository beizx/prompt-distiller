"""Offline checks for the three-stage review path."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CORE=Path(__file__).resolve().parents[1]/'plugins/prompt-distiller/core'
sys.path.insert(0,str(CORE))
import pd,revision,reviewer


class Verification(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        for field,value in [('HOME',self.home),('CONFIG',self.home/'settings.json')]:
            m=patch.object(pd,field,value)
            m.start()
            self.addCleanup(m.stop)
        self.s=pd.configure(dict(output=tmp.name,local_loras=False))
        self.draft=dict(title='临时稿',zh='左侧',en='{{subject}} on right',variables={'subject':'tree'})

    def begin(self,kind='image',reply='1. 左右相反\n2. 不必要的建议',draft=None):
        fake=dict(suggestions=reply,provider='bailian',model='testing',tokens=10)
        with patch.object(reviewer,'review',return_value=fake) as request:
            result=revision.begin(self.home,kind,draft or self.draft,self.s,once=True)
            request.assert_called_once()
        p=result['plan']
        p['checks']={key:'原件依据 '+key for key in p['checks']}
        for row in p['decisions']:
            row.update(action='keep',reason='与原件一致')
        return p

    def test_controls(self):
        with patch.object(reviewer,'review',side_effect=AssertionError):
            for kind in revision.SWITCH:
                with self.assertRaisesRegex(ValueError,'未开启'):
                    revision.begin(self.home,kind,self.draft,self.s)
        for tag in ['文本','图片','视频']:
            guide=pd.guide('#'+tag+'#')
            for word in ['三级复核','--verify','--local','--once']:
                self.assertIn(word,guide)
        auto=pd.configure({'text_review':True,'video_review':True})
        self.assertFalse(auto['bailian_review'])
        with self.assertRaises(ValueError):
            pd.configure({'video_review':'true'})
        self.assertFalse(pd.configure({'review_provider':'openai'})['text_review'])

    def test_suggestions_and_binding(self):
        p=self.begin()
        self.assertEqual(len(p['decisions']),2)
        for invalid in [dict(p,decisions=[]),dict(p,decisions=p['decisions'][:1]*2),
                        dict(p,checks={}),dict(p,review_id='../other')]:
            with self.assertRaises(ValueError):
                pd.save('image',self.draft,self.s,verify=invalid)
        for kind,obj in [('image',dict(self.draft,title='别的稿')),('video',self.draft)]:
            with self.assertRaisesRegex(ValueError,'不匹配'):
                pd.save(kind,obj,self.s,verify=p)
        new='{{subject}} on left'
        p['decisions'][0].update(action='fix',edits={'en':new},reason='左侧可见树')
        out=pd.save('image',self.draft,self.s,verify=p)
        folder=Path(out['saved'])
        self.assertEqual(json.loads((folder/'prompt.json').read_text('utf8'))['en'],new)
        self.assertIn('tree on left',(folder/'en.txt').read_text('utf8'))
        self.assertIn('原稿',(folder/'复核记录.md').read_text('utf8'))
        self.assertNotIn('不必要的建议',(folder/'prompt.json').read_text('utf8'))
        self.assertEqual(out['verification']['changes'],1)
        self.assertIn('right',self.draft['en'])
        with self.assertRaisesRegex(ValueError,'找不到'):
            pd.save('image',self.draft,self.s,verify=p)

    def test_untrusted_and_template(self):
        p=self.begin()
        for edits in [{'en':'tree'}, {'variables.secret':'a'}, {'title':'overwrite'},
                      {'en':'{{other}}'}, {'en':'{{subject}} {{subject}}'}, {'en':'{{invalid'}]:
            new=deepcopy(p)
            new['decisions'][0].update(action='fix',edits=edits)
            with self.assertRaises(ValueError):
                pd.save('image',self.draft,self.s,verify=new)
        p['decisions'][0]['edits']={'zh':'修改'}
        with self.assertRaises(ValueError):
            pd.save('image',self.draft,self.s,verify=p)
        self.assertFalse((self.home/'图片').exists())

    def test_local_cli_and_missed_facts(self):
        data=dict(title='对照',zh='晴天',en='sunny')
        f=self.home/'original.json'
        f.write_text(json.dumps(data),'utf8')
        def cli(*args):
            return json.loads(subprocess.check_output([sys.executable,'-B','-X','utf8',CORE/'pd.py',*args],
                env=dict(os.environ,PROMPT_DISTILLER_HOME=str(self.home))))
        result=cli('review',f,'--kind','text','--local')
        self.assertEqual(result['tokens'],0)
        plan=result['plan']
        plan['checks']=dict(source='第二段',facts='雨',voice='陈述')
        plan['extra']=[dict(reason='第二段有雨',edits=dict(zh='雨天',en='rainy'))]
        p=self.home/'verdict.json'
        p.write_text(json.dumps(plan),'utf8')
        out=cli('save','novel',f,'--verify',p)
        self.assertIn('仅本地',out['verification']['status'])
        self.assertIn('雨天',(Path(out['saved'])/'中文.md').read_text('utf8'))
        self.assertEqual(json.loads(f.read_text('utf8')),data)

    def test_source_pending(self):
        plan=self.begin('text','无需修改')
        self.assertFalse(plan['decisions'])
        plan['checks']['facts']=None
        with self.assertRaisesRegex(ValueError,'核对不完整'):
            pd.save('text',self.draft,self.s,verify=dict(plan,extra=[dict(reason='猜测',edits={'zh':'右侧'})]))
        out=pd.save('text',self.draft,self.s,verify=plan)
        self.assertEqual(out['verification']['status'],'待核实')

    def test_video_retry_and_export(self):
        d=dict(self.draft,shots=[dict(start=0,end=2,zh='右移',en='left')])
        p=self.begin('video','1. 移动方向相反',d)
        p['decisions'][0].update(action='fix',edits={'shots.0.end':0})
        with self.assertRaises(ValueError):
            pd.save('video',d,self.s,verify=p)
        p['decisions'][0].update(edits={'shots.0.zh':'左移'})
        out=pd.save('video',d,self.s,verify=p)
        self.assertIn('左移',Path(out['captions']).read_text('utf8'))
        self.assertIn('左移',Path(out['storyboard']).read_text('utf8'))

    def test_pure_style(self):
        d=dict(self.draft,scope='style',style='paint',style_zh='油画')
        p=self.begin('image','无需修改',d)
        p['extra']=[dict(reason='原图质感',edits={'style':'oil paint'})]
        out=pd.save('image',d,self.s,verify=p)
        self.assertEqual((Path(out['saved'])/'en.txt').read_text('utf8'),'oil paint')

    def test_coincident_changes(self):
        plan=self.begin()
        plan['decisions'][1].update(action='merge',into=1)
        with self.assertRaisesRegex(ValueError,'合并'):
            pd.save('image',self.draft,self.s,verify=plan)
        plan['decisions'][0].update(action='fix',edits=dict(en='{{subject}} on left'))
        out=pd.save('image',self.draft,self.s,verify=plan)
        self.assertIn('并入第 1 项',Path(out['verification']['report']).read_text('utf8'))

    def test_clipped(self):
        msg=dict(suggestions='1. 方向',provider='bailian',model='test',tokens=90,truncated=True)
        with patch.object(reviewer,'review',return_value=msg):
            data=revision.begin(self.home,'image',self.draft,self.s,once=True)
        self.assertIn('截断',data['notice'])
        p=data['plan']
        p['decisions'][0]['reason']='不完整'
        out=pd.save('image',self.draft,self.s,verify=p)
        self.assertEqual(out['verification']['pending'],[1])
        self.assertIn('截断',out['verification']['notice'])
