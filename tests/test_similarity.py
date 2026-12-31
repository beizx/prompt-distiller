"""Per-turn similarity intent, clarification, and output/verification contracts."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

CORE=Path(__file__).resolve().parents[1]/'plugins/prompt-distiller/core'
sys.path.insert(0,str(CORE))
import pd, precision, reviewer, revision, similarity


class Similarity(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        for field,value in [('HOME',self.home),('CONFIG',self.home/'settings.json')]:
            m=patch.object(pd,field,value)
            m.start()
            self.addCleanup(m.stop)
        self.s=pd.configure(dict(output=tmp.name,local_loras=False))

    def test_explicit(self):
        cases={'分析这张图，相似度90%':90,'相似大概90%':90,'原图相似度约为 ９０％':90,'和原图九成像':90,
               '90%左右':90,'九成半':95,'百分之九十五':95,'相似度 90 左右':90,
               '只要画风90%，角色换成猫':90,'相似度为0%':0,'相似 100%':100,
               '大概与原图相似，约 90.5%':90.5,'风格相似 85%，主体占画面 30%':85,
               '与原图七成相似，左上取样 60%':70,'相似度 80%，第 5-9 秒':80,
               '跟原文一样，百分之八十':80,'90%相似':90,'90':90}
        for cmd,value in cases.items():
            with self.subTest(cmd=cmd):
                self.assertEqual(similarity.parse(cmd),('target',value))
                self.assertIn('"similarity":'+str(value),pd.guide('#图片# '+cmd))

    def test_ask_before_any_work(self):
        pd.configure(dict(bailian_review=True,text_review=True,video_review=True))
        for tag,detail in [('图片','大概与原图相似'),('文本','文风和原文差不多'),('小说','模仿语气'),
                           ('视频','运镜尽量贴近原视频'),('图片','像原图一点，亮度 60%'),
                           ('图片','尽量与原图保持一致'),('图片','尽量还原'),('图片','不要太像'),('图片','风格类似')]:
            with self.subTest(detail=detail):
                result=pd.guide('#'+tag+'# '+detail)
                self.assertIn('相似度是多少',result)
                self.assertNotIn('--once',result)
                self.assertNotIn('save ',result)
                self.assertNotIn('pd.py',result)
                self.assertIn('目标相似度 90%',pd.guide('#'+tag+'# 90%'))
        self.assertFalse((self.home/'reviews').exists())

    def test_other_numbers_and_text(self):
        for s in ['只提画风','人物占画面90%','左上 50%','拆解行人接近灯杆的动作','前 90 秒',
                  '取景放大120%','1 2','选 1 2','\r\n相似度90%','不要模仿，列人物','对比两张图','@相似度90%.jpg 提取光影',
                  '按原文取样\n与原图相似90%','提取人物，原文：模仿大约90%','分析“与原图相似90%”这句话']:
            self.assertEqual(similarity.parse(s),('none',None),s)
        self.assertEqual(similarity.parse('比较两张图的相似度')[0],'measure')
        self.assertFalse(pd.guide('90%'))
        for cmd in ['#文本# 1','#小说# 1 2','#文本#\r\n模仿程度90%']:
            self.assertNotIn('本次目标相似度',pd.guide(cmd))
        self.assertIn('本次目标相似度 1%',pd.guide('#文本# 1%'))
        self.assertNotIn('本次目标相似度',pd.guide('#图片# 看构图'))

    def test_invalid(self):
        for s in ['相似-1%','相似度101%','相似度110','80%~90%','相似度70到90%','八九成像','画风90%，构图50%']:
            self.assertIn('本轮只',pd.guide('#图片# '+s),s)
        for v in [True,-1,200,None,float('nan'),'90%']:
            with self.assertRaises(ValueError):
                pd.save('text',dict(title='x',en='x',zh='x',similarity=v),self.s)
        with self.assertRaises(ValueError):
            similarity.check({'similarity':90,'similarity_focus':'运镜'},'text')
        self.assertFalse((self.home/'人格').exists())

    def test_review_and_exports(self):
        for k,focus in [('text','文风'),('image','画风'),('video','运镜')]:
            d=dict(title=k,zh='水墨',en='ink',similarity=90,similarity_focus=focus)
            if k=='image':
                d.update(scope='style',style='ink',style_zh='水墨')
                self.assertEqual(precision.prepare(d,self.s)['similarity'],90)
            self.assertEqual(json.loads(reviewer.draft(d,k))['similarity'],90)
            p=revision.begin(self.home,k,d,self.s,local=True)['plan']
            self.assertIn('similarity',p['checks'])
            p['checks']={key:'参考片段，保留主要特点' for key in p['checks']}
            with self.assertRaisesRegex(ValueError,'不匹配'):
                pd.save(k,dict(d,similarity=60),self.s,verify=p)
            out=pd.save(k,d,self.s,verify=p)
            folder=Path(out['saved'])
            for name in (['中文.md','English.md'] if k=='text' else ['zh.txt','en.txt','ComfyUI.md','prompt.json']):
                self.assertIn('90%',(folder/name).read_text('utf8'))
            self.assertIn(focus+'目标相似度 90%',(folder/'复核记录.md').read_text('utf8'))
            if k!='text':
                self.assertNotIn('90%',json.loads((folder/'prompt.json').read_text('utf8'))['editable_positive'])

    def test_focus_and_persona(self):
        d=dict(title='周',zh='周',en='Zhou',similarity=70,profile='persona',
               facets={'character':{'zh':'沉着','en':'Calm'}})
        md=pd.novel_markdown(d,'zh')
        self.assertIn('~~~text\n指定范围目标相似度 70%',md)
        self.assertNotIn('similarity',json.loads(reviewer.draft(dict(zh='风',en='wind'),'text')))
        self.assertGreaterEqual(len({similarity.policy(n) for n in [0,20,40,70,90,100]}),6)
