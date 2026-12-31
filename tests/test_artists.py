"""Anima tags must remain separate from content, authorship and weights."""
from pathlib import Path
import json
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

CORE=Path(__file__).resolve().parents[1]/'plugins/prompt-distiller/core'
sys.path.insert(0,str(CORE))
import artists, collection_tools, pd, precision, reviewer, revision


class Anima(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        for key,val in [('HOME',root),('CONFIG',root/'settings.json')]:
            p=patch.object(pd,key,val)
            p.start()
            self.addCleanup(p.stop)
        self.s=pd.configure(dict(output=tmp.name,local_loras=False,target_model='anima'))
        self.d=dict(title='花径',en='A {{subject}} on the path',zh='小猫走在路上',
            variables={'subject':'cat'},scope='match',composition='wide shot',composition_zh='全景',
            style='intricate translucent prismatic highlights',style_zh='虹彩通透的细线',
            negative='blur',negative_zh='模糊')

    def test_traits(self):
        self.assertEqual(len(artists.PROFILES),20)
        for name,profile in artists.PROFILES.items():
            self.assertTrue(set(profile.split())<=set(artists.TRAITS),name)
            self.assertEqual(artists.tags(name)[0]['tag'],'@'+name)
        self.assertFalse(artists.rank('虹彩 棱镜 虹彩'))
        self.assertEqual(artists.rank('梦幻 透光 虹彩 细线 繁复')[0]['tag'],'@fuzichoco')

    def test_controlled_variants(self):
        result=pd.save('image',dict(self.d,similarity=90),self.s)
        folder=Path(result['saved'])
        card=json.loads((folder/'prompt.json').read_text('utf8'))
        v=card['prompt_variants']
        self.assertEqual(card['editable_positive'],v['hybrid'])
        self.assertTrue(v['hybrid'].startswith(v['tag']))
        self.assertTrue(v['hybrid'].endswith(v['description']))
        self.assertNotIn('90%',v['hybrid'])
        self.assertNotIn('translucent',v['tag'])
        self.assertNotIn('@',v['description'])
        for key,prompt in v.items():
            rendered=collection_tools.render(card,dict(subject='bird'),key)
            self.assertEqual(rendered['negative'],'blur')
            self.assertEqual(rendered['positive'],prompt.replace('{{subject}}','bird'))
            self.assertEqual(prompt.count('wide shot'),1)
        for name in ('Anima.txt','ComfyUI.md'):
            self.assertIn('@fuzichoco',(folder/name).read_text('utf8'))
        self.assertNotIn('@fuzichoco',(folder/'en.txt').read_text('utf8'))

    def test_roles_escape_and_manual_priority(self):
        self.s=pd.configure(dict(artist_names='@lack'))
        d=dict(self.d,artist_mode='tag',artist_tags=[dict(tag='mocha_(cotton)',role='光影'),dict(tag='@tiv',role='线条')])
        a=precision.prepare(d,self.s)
        self.assertEqual(a['artist_match']['source'],'指定')
        self.assertIn(r'@mocha \(cotton\), @tiv',precision.compile_prompt(a))
        self.assertNotIn('lack',precision.compile_prompt(a))
        self.assertEqual(a['artist_match']['selected'][1]['role'],'线条')
        self.assertIn('@lack',precision.compile_prompt(precision.prepare(self.d,self.s)))
        self.assertNotIn('@lack',precision.compile_prompt(precision.prepare(dict(self.d,artist_tags=[]),self.s)))

    def test_scope(self):
        a=precision.prepare(dict(self.d,scope='style'),self.s)
        self.assertNotIn('subject',precision.compile_prompt(a))
        self.assertNotIn('wide shot',precision.compile_prompt(a))
        d=dict(self.d,scope='character',subject='a cat',subject_zh='猫',artist_tags=['@x'])
        a=precision.prepare(d,self.s)
        self.assertNotIn('artist_match',a)
        self.assertEqual(precision.compile_prompt(a),'a cat')
        for base in ['moss','auto','sdxl','krea2']:
            a=precision.prepare(dict(self.d,artist_tags=['@x'],target_model=base),self.s)
            self.assertNotIn('artist_tags',a)
            self.assertNotIn('@',precision.compile_prompt(a))
            with self.assertRaises(ValueError):
                precision.compile_prompt(a,'tag')

    def test_distinguish_attachments(self):
        pd.configure(dict(target_model='auto'))
        self.assertIn('target_model=anima',pd.guide('#图片# 用Anima提取画风'))
        self.assertIn('target_model=anima',pd.guide('#图片# @fuzichoco 画风'))
        self.assertIn('artist_mode=tag',pd.guide('#图片# Anima 只用画师标签'))
        self.assertIn('target_model=anima',pd.guide('#图片# 用@fuzichoco 提取画风'))
        self.assertIn('target_model=auto',pd.guide('#图片# 不用画师标签，只看画面'))
        self.assertIn('target_model=moss',pd.guide('#图片# 用MOSS，不加画师标签'))
        self.assertIn('target_model=auto',pd.guide('#图片# @anima.png 提取画风'))
        self.assertIn('target_model=auto',pd.guide('#图片#\n@fuzichoco 画风'))
        self.assertIn('相似度是多少',pd.guide('#图片# Anima 画风和原图差不多'))
        self.assertEqual(pd.settings()['target_model'],'auto')

    def test_fallback(self):
        for changes in [dict(style='tint',style_zh='着色'),dict(similarity=20),dict(similarity=0,artist_mode='tag')]:
            a=precision.prepare(dict(self.d,**changes),self.s)
            self.assertEqual(set(a['prompt_variants']),{'description'})
            self.assertTrue(a['artist_match']['note'])
            with self.assertRaises(ValueError):
                precision.compile_prompt(a,'hybrid')

    def test_validation(self):
        for val in [['a','b','c','d'],['a','A'],['x:1.1'],['@art.PNG'],['a\nb'],['https://a'],['x)'],[dict(tag='a',role='人物')]]:
            with self.assertRaises(ValueError):artists.tags(val)
        with self.assertRaises(ValueError):pd.configure(dict(artist_mode='bad'))
        with self.assertRaises(ValueError):precision.prepare(dict(self.d,en='@tiv, a cat'),self.s)

    def test_receipt(self):
        a=precision.prepare(self.d,self.s)
        draft=json.loads(reviewer.draft(a))
        self.assertEqual(draft['artist_tags'],a['artist_match']['selected'])
        self.assertNotIn('prompt_variants',draft)
        p=revision.begin(pd.HOME,'image',self.d,self.s,local=True)['plan']
        self.assertIn('artists',p['checks'])
        p['checks']={k:'已核对原图' for k in p['checks']}
        with self.assertRaisesRegex(ValueError,'不匹配'):
            pd.save('image',dict(self.d,artist_tags=['tiv']),self.s,verify=p)
        p['extra']=[dict(reason='校正细节',edits={'style':'paper grain watercolor ink wash','style_zh':'纸纹水彩墨线'})]
        with self.assertRaisesRegex(ValueError,'候选变化'):
            pd.save('image',self.d,self.s,verify=p)
        p['extra']=[]
        record=pd.save('image',self.d,self.s,verify=p)
        self.assertIn('@fuzichoco',(Path(record['saved'])/'复核记录.md').read_text('utf8'))

    def test_feedback(self):
        self.assertFalse(artists.feedback(dict(delta={'luma':2})))
        self.assertEqual(artists.feedback(dict(delta={'luma':20,'saturation_pct':-21,'contrast':10})),
                         ['richer color saturation','softer overall exposure'])
