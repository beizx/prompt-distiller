"""Regression cases for the three input pipelines. No external API calls."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image
import cv2
import numpy as np

CORE=Path(__file__).resolve().parents[1]/'plugins/prompt-distiller/core'
sys.path.insert(0,str(CORE))
import book,collection_tools,material,pd,reviewer,storyboard,visual


class Flows(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.s=dict(pd.DEFAULTS,output=str(self.home),local_loras=False)
        for field,value in [('HOME',self.home),('CONFIG',self.home/'settings.json')]:
            mock=patch.object(pd,field,value)
            mock.start()
            self.addCleanup(mock.stop)
        pd.configure(self.s)

    def cli(self,*args,body=None,fail=False):
        p=subprocess.run([sys.executable,'-X','utf8',CORE/'pd.py',*args],
                         input=json.dumps(body),capture_output=True,encoding='utf8',
                         env=dict(os.environ,PROMPT_DISTILLER_HOME=str(self.home)),timeout=15)
        if fail:
            self.assertNotEqual(p.returncode,0)
            return p.stderr
        self.assertEqual(p.returncode,0,p.stderr)
        return json.loads(p.stdout)

    def test_modes(self):
        pd.configure(dict(text_goal='dialogue',multi_image='common',video_goal='camera'))
        for tag,word in [('文本','对白与语气'),('图片','只取共同画风'),('视频','运镜与构图')]:
            self.assertIn(word,pd.guide('#'+tag+'#'))
        with self.assertRaises(ValueError):
            pd.configure({'video_goal':'other'})

    def test_docx_table(self):
        p=self.home/'对白.docx'
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('word/document.xml','<w:document xmlns:w="word"><w:body><w:p><w:r><w:t>小林说：</w:t><w:t>“等我。”</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>天亮了。</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
            z.writestr('word/comments.xml','private')
        text=book.read(p)
        self.assertEqual(text,'小林说:“等我。”\n天亮了。')
        stats=self.cli('overview',p,'--dialogue')
        self.assertEqual(stats['paragraphs'],2)
        self.assertGreater(stats['quoted_pct'],0)
        self.assertEqual(stats['samples'][0]['offset'],0)

    def test_pdf(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest('optional PDF reader')
        p=self.home/'两页.pdf'
        with pymupdf.open() as doc:
            for text in ['Early scene.','Later scene.']:
                doc.new_page().insert_text((60,100),text)
            doc.save(p)
        text=book.read(p)
        data=self.cli('overview',p,'--span',str(text.index('Later')),str(len(text)))
        self.assertEqual(data['samples'][0]['page'],2)
        self.assertNotIn('Early',data['samples'][0]['text'])

    def test_text_span(self):
        text='秘密'+('今天雨好大。小明说：“回来吧。”\n'*300)+'秘密'
        kwargs=dict(focus=['小明'],span=(2,len(text)-2))
        a,b=[material.overview(text,600,page=n,**kwargs) for n in (1,2)]
        self.assertTrue(a['has_more'])
        self.assertLess(a['samples'][-1]['offset'],b['samples'][0]['offset'])
        self.assertLessEqual(sum(len(x['text']) for x in a['samples']),600)
        self.assertNotIn('秘密',str(a))
        self.assertEqual(material.overview(text,400,focus=['.*'])['samples'],[])

    def test_new_facets(self):
        field=dict(en='Vary sentence openings.',zh='变换句首。',evidence=[12])
        r=dict(title='测试',en='Use fragments.',zh='用短句。',profile='style',facets=dict(rhythm=field))
        self.assertIn('句式和节奏',pd.novel_markdown(r,'zh'))
        r.update(profile='persona',facets=dict(character=field,triggers=dict(zh='遇到大雨先找伞。',en='Look for an umbrella in rain.')))
        self.assertIn('Triggers',pd.novel_markdown(r,'en'))

    def test_transparency(self):
        im=Image.new('RGBA',(90,90),(0,0,255,0))
        im.paste((255,0,0,255),(30,0,90,90))
        summary=visual.measure(im)
        self.assertEqual(summary['palette'],['#ff0000'])
        self.assertEqual(summary['visible_pct'],66.67)
        self.assertIsNone(summary['tone']['luma_grid'][0])
        self.assertEqual(visual.compare(summary,summary)['adjustments'],[])
        with self.assertRaises(ValueError):
            visual.measure(im,region=[0,0,25,100])

    def test_gallery(self):
        files=[]
        for i,color in enumerate(['blue','green']):
            p=self.home/f'{i}.png'
            im=Image.new('RGB',(150,100),color)
            im.paste('red',(0,0,75,100))
            im.save(p)
            files.append(p)
        result=self.cli('image',files[0],'--more',files[1])
        self.assertEqual(result['common_swatches'],['#ff0000'])
        self.assertEqual(result['references'][1]['index'],2)
        data=self.cli('image',files[0],'--region','0','0','50','100')
        self.assertEqual(data['size'],[75,100])
        self.assertEqual(data['palette'],['#ff0000'])
        r=dict(scope='style',title='色彩',en='warm',zh='暖',style='warm',style_zh='暖')
        saved=pd.save('image',r,self.s,files[0],more=files[1:])
        md=Path(saved['handoff']).read_text('utf8')
        self.assertIn('reference_summary',md)
        self.assertNotIn(str(self.home),md)
        with self.assertRaises(ValueError):
            visual.profile(files[0],region=[100,0,20,100])

    def test_reuse(self):
        card=dict(title='草稿',en='{{subject}}, rim light',zh='猫',style='blue ink',
                  variables={'subject':'cat'},negative='rim light')
        result=pd.save('image',card,self.s)
        self.assertIn('rim light',str(result['warnings']))
        p=Path(result['saved'])/'prompt.json'
        before=p.read_bytes()
        d=self.cli('render',p,body={'subject':'bird'})
        self.assertIn('bird',d['positive'])
        self.assertNotIn('cat',d['positive'])
        self.assertEqual(before,p.read_bytes())
        self.assertIn('模板没有变量',self.cli('render',p,body={'scene':'new'},fail=True))

    def test_motion(self):
        img=np.random.default_rng(111).integers(0,240,size=(144,256,3),dtype=np.uint8)
        shifted=cv2.warpAffine(img,np.float32([[1,0,4],[0,1,0]]),(256,144))
        result=storyboard.transition(img,shifted)
        self.assertEqual(result['state'],'tracked')
        self.assertAlmostEqual(result['dx_pct'],4/256*100,delta=.3)

    def test_video_evidence(self):
        p=self.home/'片段.avi'
        w=cv2.VideoWriter(str(p),cv2.VideoWriter_fourcc(*'MJPG'),10,(64,48))
        for i in range(30):
            w.write(np.full((48,64,3),10 if i<15 else 225,dtype=np.uint8))
        w.release()
        vtt=self.home/'旁白.vtt'
        vtt.write_text('WEBVTT\n\n00:00.000 --> 00:00.600\nskip\n\n00:00.800 --> 00:02.500 align:start\n<i>look</i>\n','utf8')
        self.assertIn('look',book.read(vtt))
        o=self.cli('video',p,'--start','1','--end','2','--subtitles',vtt,'--frames','4','--uniform')
        self.assertEqual(o['subtitles'],[[1,2,'look']])
        self.assertEqual(len(o['samples']),4)
        self.assertIn('possible_cut',str(o['transitions']))
        with Image.open(Path(o['directory'])/o['overview']) as im:
            self.assertEqual(im.size,(640,436))
        self.assertNotIn('overview',pd.video(p,0,1,2,True,sheet=False))

    def test_shots(self):
        shot=dict(start=1.125,end=2,zh='抬手',en='Raise hand',camera='static')
        card=dict(title='分镜测试',en='action',zh='动作',shots=[shot],continuity='same coat')
        out=pd.save('video',card,self.s)
        self.assertIn('Raise hand',Path(out['storyboard']).read_text('utf8'))
        self.assertEqual(material.subtitles(Path(out['captions'])),[[1.125,2,'抬手']])
        self.assertIn('same coat',Path(out['handoff']).read_text('utf8'))
        with self.assertRaises(ValueError):
            pd.save('video',dict(card,shots=[shot,shot]),self.s)
        self.assertEqual(len(list((self.home/'视频').iterdir())),1)

    def test_review_is_opt_in(self):
        pd.configure({'bailian_review':True})
        p=self.home/'data.json'
        card=dict(en='First',zh='第一',facets={'voice':dict(zh='轻声',en='Quiet',evidence='private')},
                  shots=[dict(zh='安静',en='Silent',source='private')],metadata='private',subtitles='private')
        p.write_text(json.dumps(card),'utf8')
        for kind in ('text','video'):
            self.assertNotIn('private',reviewer.draft(card,kind))
            self.assertIn('未开启',self.cli('review',p,'--kind',kind,fail=True))
        self.assertIn('Quiet',reviewer.draft(card,'text'))
        self.assertIn('Silent',reviewer.draft(card,'video'))
        self.assertNotIn('Quiet',reviewer.draft(card,'video'))
