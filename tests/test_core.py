import json, os, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'plugins/prompt-distiller/core'))
import book, pd


class Cases(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home=Path(folder.name)
        for key,value in {'HOME':self.home,'CONFIG':self.home/'settings.json'}.items():
            context=patch.object(pd,key,value)
            context.start()
            self.addCleanup(context.stop)
        self.source=ROOT/'示例小说.txt'

    def test_triggers(self):
        for s in ['请看 #图片#','\n#小说#','> #小说#','普通聊天','＃小说＃','\x60#视频#\x60','#小说#测试','#图片##视频#']:
            self.assertFalse(pd.guide(s))
        for s in ['#视频#','#图片# test','#小说#\n选 1+2 3']:
            self.assertTrue(pd.guide(s))
        pd.configure(dict(pd.settings(),enabled=False))
        self.assertFalse(pd.guide('#视频#'))

    def test_novel(self):
        scanned=book.scan(self.source,self.home,1)
        self.assertEqual(scanned,book.scan(self.source,self.home,1))
        self.assertNotIn('暴雨',str(scanned))
        self.assertEqual(scanned['total'],4)
        self.assertIn('艾莉丝',str(scanned['people'][2]['check']))
        picks=book.select(self.source,self.home,scanned['book'],['1','3+4'],400)
        self.assertEqual([len(c['names']) for c in picks],[1,2])
        self.assertIn('爱丽丝',str(picks[1]['excerpts']))
        with self.assertRaises(ValueError):
            book.select(self.source,self.home,'wrong',['1'],400)

    def test_coappearance(self):
        people=book.index('莉娜答道：“是我。”丽娜说：“不。”莉娜和丽娜一起走了。')
        self.assertEqual(len(people),2)
        self.assertFalse(any('check' in r for r in people))

    def test_gbk(self):
        path=self.home/'test.txt'
        path.write_bytes('王浩说完。小明点头。'.encode('gbk'))
        self.assertEqual(book.read(path),'王浩说完。小明点头。')

    def test_epub(self):
        path=self.home/'a.epub'
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('META-INF/container.xml','<container><rootfile full-path="OEBPS/book.opf"/></container>')
            z.writestr('OEBPS/book.opf','<package><manifest><item id="a" href="a.xhtml"/><item id="b" href="b.xhtml"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>')
            z.writestr('OEBPS/a.xhtml','<p>苏晚笑了。</p>')
            z.writestr('OEBPS/b.xhtml','<script>skip</script><p>林默点头。</p>')
        self.assertEqual(book.read(path).strip(),'林默点头。\n\n苏晚笑了。')

    def test_archive(self):
        s=pd.configure(dict(pd.settings(),output=str(self.home/'结果')))
        obj={'title':'../试验','en':'Hello','zh':'你好'}
        a=Path(pd.save('novel',obj,s)['saved'])
        b=Path(pd.save('novel',obj,s)['saved'])
        self.assertNotEqual(a,b)
        self.assertEqual(a.parent,self.home/'结果/人格')
        self.assertEqual({f.name for f in a.iterdir()},{'中文.md','English.md'})
        self.assertIn('你好',(a/'中文.md').read_text('utf8'))
        self.assertIn('Hello',(a/'English.md').read_text('utf8'))
        self.assertNotIn('前期',(a/'中文.md').read_text('utf8'))
        for kind in ('image','video'):
            media=Path(pd.save(kind,obj,s)['saved'])
            self.assertEqual({f.name for f in media.iterdir()},{'prompt.json','zh.txt','en.txt','ComfyUI.md'})
            self.assertEqual(json.loads((media/'prompt.json').read_text('utf8'))['kind'],kind)

    def test_independent_outputs(self):
        paths={kind+'_output':str(self.home/(kind+' 空格')) for kind in ('text','image','video')}
        pd.configure(paths)
        for kind in ('text','image','video','novel'):
            record=dict(title='示例',en='Example',zh='示例')
            path=Path(pd.save(kind,record,pd.settings())['saved'])
            key='text' if kind=='novel' else kind
            self.assertEqual(path.parent,Path(paths[key+'_output']))
        with self.assertRaises(ValueError):
            pd.configure({'video_output':'../test'})
        s=pd.configure({'text_output':'','output':str(self.home)})
        self.assertEqual(pd.output_dir(s,'novel'),self.home/'人格')
        self.assertEqual(s['video_output'],paths['video_output'])

    def test_style(self):
        self.assertIn('excerpt',pd.guide('#文本# 一段随笔'))
        self.assertFalse(pd.guide('参考 #文本#'))
        self.assertFalse(pd.guide('#文本#误触'))
        text=self.home/'随笔.md'
        text.write_text('开头'+'短句。'*800+'结尾',encoding='utf8')
        parts=pd.excerpt(text,400)
        self.assertEqual(len(parts),3)
        self.assertLessEqual(sum(len(t) for _,t in parts),400)
        self.assertTrue(parts[-1][1].endswith('结尾'))
        record=dict(title='随笔',zh='短句',en='Short sentences',profile='style')
        folder=Path(pd.save('text',record,dict(pd.settings(),output=str(self.home)))['saved'])
        self.assertIn('表达风格',(folder/'中文.md').read_text('utf8'))

    def test_comfy_card(self):
        record=dict(title='摄影',en='{{subject}} in {{scene}}',zh='示例',style='ink',negative='blur',
                    observed={'size':[720,480]},suggested={'steps':20},variables={'subject':'fox'},
                    timeline=['0-2s'],camera='pan',source='private path')
        out=pd.save('video',record,dict(pd.settings(),output=str(self.home)))
        md=Path(out['handoff']).read_text('utf8')
        data=json.loads(md.split('```json')[1].split('```')[0])
        self.assertEqual(data['variables'],dict(subject='fox',scene=None))
        for key in ('style','negative','observed','suggested','timeline','camera'):
            self.assertEqual(data[key],record[key])
        self.assertNotIn('private path',md)
        self.assertIn('ComfyUI.md',pd.guide('#图片#'))
        self.assertIn('ComfyUI.md',pd.guide('#视频#'))

    def test_reference_metrics(self):
        from PIL import Image
        import visual
        a=visual.measure(Image.new('RGB',(9,9),'white'))
        b=visual.measure(Image.new('RGB',(9,9),'black'))
        self.assertEqual(a['tone']['bright_pct'],100)
        self.assertEqual(b['tone']['dark_pct'],100)
        self.assertEqual(visual.compare(a,b)['delta']['luma'],-255)
        self.assertEqual(visual.compare(a,a)['adjustments'],[])
        self.assertEqual(sum(a['palette_pct']),100)
        small=visual.measure(Image.new('RGB',(1,1),'red'),False)
        self.assertNotIn('palette',small)
        self.assertNotIn('saturation_pct',small['tone'])
        self.assertEqual(len(small['tone']['luma_grid']),9)

    def test_reference_handoff(self):
        from PIL import Image
        path=self.home/'private-ref.png'
        Image.new('RGB',(12,8),'#ffeef0').save(path)
        r=dict(title='画风',en='soft light, {{subject}}',zh='柔光',variables={'subject':'cat'},
               layout=['top left'],details=['silk'],short_prompt='soft cat')
        s=dict(pd.settings(),output=str(self.home))
        dest=Path(pd.save('image',r,s,path)['saved'])
        md=(dest/'ComfyUI.md').read_text('utf8')
        self.assertNotIn(path.name,md)
        self.assertIn('ControlNet',md)
        for field in ['top left','silk','soft cat','high-key','{{subject}}','luma_grid']:
            self.assertIn(field,md)
        self.assertEqual((dest/'en.txt').read_text('utf8'),'soft light, cat')
        self.assertNotIn('observed',r)
        r['intent']='style'
        other=Path(pd.save('image',r,s,path)['handoff']).read_text('utf8')
        self.assertIn('风格参考',other)
        self.assertNotIn('0.25',other)
        self.assertIn('--reference',pd.guide('#图片#'))
        with self.assertRaises(ValueError):
            pd.save('video',r,s,path)

    def test_chat_image_prompts(self):
        from PIL import Image
        src=self.home/'ref.png'
        Image.new('RGB',(12,8),'#ffeef0').save(src)
        s=dict(pd.settings(),output=str(self.home))
        card=dict(title='猫',en='a {{subject}}',variables={'subject':'cat'},zh='一只猫。',
                  style='ink lines.',style_zh='墨线。',composition='upper left.',composition_zh='左上角。',
                  negative='gloss',negative_zh='强反光')
        folder=Path(pd.save('image',card,s,src)['saved'])
        for lang,expected in [('zh',['请生成','墨线','一只猫','左上角','请避免强反光']),
                              ('en',['Generate','ink lines','a cat','upper left','Avoid gloss'])]:
            text=(folder/(lang+'.txt')).read_text('utf8')
            self.assertNotIn('{{',text)
            for phrase in expected+['12:8']:
                self.assertIn(phrase,text)
        md=(folder/'ComfyUI.md').read_text('utf8')
        self.assertIn('ink lines. a {{subject}} upper left.',md)
        self.assertNotIn('Generate one image',md)
        other=Path(pd.save('image',dict(card,intent='style'),s,src)['saved'])
        for file in ['zh.txt','en.txt']:
            self.assertNotRegex((other/file).read_text('utf8'),r'12:8|upper left|左上角')
        for bad in [dict(variables={}),dict(style_zh=' '),dict(zh='{{subject}}'),dict(negative_zh=[]),dict(composition='')]:
            with self.assertRaises(ValueError):
                pd.save('image',dict(card,**bad),s)
        for field in ['composition_zh','negative_zh','style_zh','zh.txt','en.txt']:
            self.assertIn(field,pd.guide('#图片#'))

    def test_image_color_cast(self):
        import visual
        from PIL import Image
        a=Image.new('RGB',(10,10),(105,120,165))
        b=Image.new('RGB',(10,10),(145,100,165))
        data=visual.compare(visual.measure(a),visual.measure(b))
        self.assertEqual(data['band_rgb']['midtones']['reference'],[105,120,165])
        self.assertIn('中间调相对偏红',str(data['adjustments']))
        self.assertNotIn('band_rgb',visual.measure(a,False))
        self.assertEqual(visual.compare(visual.measure(a,False),visual.measure(b))['band_rgb'],{})

    def test_photo(self):
        from PIL import Image,PngImagePlugin
        info=PngImagePlugin.PngInfo()
        info.add_text('prompt',json.dumps({'6':{'inputs':{'text':'ink','unknown':'hidden'}}}))
        path=self.home/'meta.png'
        Image.new('RGB',(3,3)).save(path,pnginfo=info)
        data=pd.image(path)
        self.assertIn('ink',data['nodes'])
        self.assertNotIn('hidden',data['nodes'])

    def test_staged_aliases_and_limits(self):
        import timeline
        text=''.join(f'第{i}章 旅程\n'+('艾莉丝' if i<5 else '爱丽丝')+'说道：“我会守到天亮。”'+'天黑了。'*180+'\n' for i in range(1,10))
        path=self.home/'book.txt'
        path.write_text(text,'utf8')
        key=book.scan(path,self.home,1)['book']
        for budget in (400,1800,6000):
            d=book.select(path,self.home,key,['艾莉丝+爱丽丝'],budget)[0]
            self.assertEqual(d['by'],'章节')
            self.assertEqual(d['stages']['中期']['range'],['第4章','第6章'])
            for v in d['stages'].values():
                self.assertTrue(v['evidence'])
                self.assertLessEqual(sum(len(e[-1]) for e in v['evidence']),budget//3)
                for _,offset,excerpt in v['evidence']:
                    self.assertTrue(book.read(path).startswith(excerpt,offset))
        self.assertIn('excerpts',book.select(path,self.home,key,['艾莉丝'],1800,'flat')[0])
        self.assertEqual(len(timeline.chapters(text+'第9章 旅程\n第四回中说过。')),9)

    def test_reports_do_not_speak_for_absent_person(self):
        import timeline
        text='黛玉说道：“我不想去。”'+'雨。'*500+'黛玉。”那人冷笑道：“她不会回来了。”'
        d=timeline.summarize(text,['黛玉'],1800,[])
        self.assertTrue(d['stages']['前期']['evidence'])
        self.assertFalse(d['stages']['后期']['evidence'])
        self.assertFalse(d['stages']['中期']['evidence'])

    def test_staged_files(self):
        s=dict(pd.settings(),output=str(self.home))
        obj=dict(title='林默',en='Quiet',zh='寡言',stages={'前期':dict(en='Careful',zh='谨慎'),'中期':None,'后期':None})
        obj['stages']['前期'].update(evidence=[['第2章',42]],range=['第1章','第3章'])
        obj['stages']['中期']=dict(zh='勇敢',en='Brave')
        path=Path(pd.save('novel',obj,s)['saved'])
        self.assertEqual({f.name for f in path.iterdir()},{'中文.md','English.md'})
        zh=(path/'中文.md').read_text('utf8')
        en=(path/'English.md').read_text('utf8')
        self.assertEqual(zh.count('寡言'),1)
        self.assertLess(zh.index('谨慎'),zh.index('勇敢'))
        self.assertLess(en.index('Careful'),en.index('Brave'))
        self.assertIn('Chapter 2 · 42',en)
        self.assertIn('第1章 – 第3章',zh)
        self.assertNotIn('Late stage',en)
        self.assertNotIn('后期',zh)
        self.assertNotIn('谨慎',en)
        self.assertNotIn('Quiet',zh)

    def test_adaptive(self):
        import timeline
        short='宝钗便叫黛玉道：“不要这么说话。”不知黛玉心中如何。'
        body=short+'黛玉说道：“我愿意留下来照看小猫。”'+'雨。'*50+'黛玉转身把小猫抱了起来。'+'雪。'*50+'黛玉说道：“我不愿意留下来照看小猫。”'
        text=''.join(f'第{i}章 开始\n'+body+'\n' for i in range(1,4))
        for limit in (400,1800,6000):
            result=timeline.summarize(text,['黛玉'],limit,timeline.chapters(text),adaptive=True)
            for part in result['stages'].values():
                rows=part['evidence']
                self.assertLessEqual(sum(len(r[-1]) for r in rows),limit//3)
                self.assertNotIn('不要这么说话',str(rows))
                self.assertNotIn('心中如何',str(rows))
                self.assertIn('我愿意',str(rows))
                self.assertIn('我不愿意',str(rows))
                self.assertEqual(len(rows),3)

    def test_diverse_evidence(self):
        import timeline
        passage=('小雨说道：“我要走了。”小雨转身关上房门。小雨对母亲说：“请您放心。”'
                 '小雨紧张得攥住了衣角。小雨有些吃醋，却故作轻松。'
                 '小雨道歉之后，主动修好了茶杯。阿明让小雨难过得落泪了。')
        text=''.join(f'第{i}章 春天\n'+passage+'\n' for i in range(1,4))
        d=timeline.summarize(text,['小雨'],1800,timeline.chapters(text),True)
        for phase in d['stages'].values():
            evidence=str(phase['evidence'])
            for cue in ('紧张','母亲','吃醋','道歉'):
                self.assertIn(cue,evidence)
            self.assertNotIn('落泪',evidence)

    def test_followup(self):
        text=''.join(f'第{i}章 别离\n林默向同伴道歉。'+'风。'*230+'\n' for i in range(1,7))
        path=self.home/'story.txt'
        path.write_text(text,'utf8')
        key=book.scan(path,self.home,1)['book']
        def pick(**args):
            return book.select(path,self.home,key,['林默'],400,**args)[0]
        initial=book.select(path,self.home,key,['林默'],400,'adaptive')[0]
        text=book.read(path)
        self.assertEqual(initial['anchors'],[text.find('林默'),text.rfind('林默')])
        first=pick(focus=['道歉','认错'])
        last=pick(focus=['道歉'],page=2)
        self.assertTrue(first['more'])
        self.assertFalse(last['more'])
        rows=first['scenes']+last['scenes']
        self.assertEqual(len({row[1] for row in rows}),6)
        for ch,pos,fragment in rows:
            self.assertTrue(book.read(path).startswith('林默',pos))
            self.assertEqual(fragment.count('章'),1)
            self.assertIn(ch,fragment)
        self.assertEqual(pick(at=[rows[0][1]])['scenes'],rows[:1])
        self.assertFalse(pick(focus=['.*'])['scenes'])
        with self.assertRaises(ValueError):
            pick(at=[-1])
        with self.assertRaises(ValueError):
            pick(focus=['道歉'],page=0)

    def test_rich_card(self):
        guide=pd.guide('#小说#')
        for phrase in ['--focus','--at','facets','不限字数']:
            self.assertIn(phrase,guide)
        obj=dict(title='小雨',zh='核心',en='Core',facets=dict(
            emotions=dict(zh='委屈'*4000,en='Upset',evidence=[['第3章',206]])))
        folder=Path(pd.save('novel',obj,pd.settings()|{'output':str(self.home)})['saved'])
        self.assertEqual(len(list(folder.iterdir())),2)
        self.assertEqual((folder/'中文.md').read_text('utf8').count('委屈'),4000)
        en=(folder/'English.md').read_text('utf8')
        self.assertIn('Emotional responses',en)
        self.assertIn('Chapter 3 · 206',en)
        self.assertNotIn('委屈',en)
        del obj['facets']['emotions']['en']
        with self.assertRaises(ValueError):
            pd.novel_markdown(obj,'en')

    def test_persona_card(self):
        for tag in ('#文本#','#小说#'):
            guide=pd.guide(tag)
            for marker in ('profile="persona"','unknown','known','examples','同一事实只写一次'):
                self.assertIn(marker,guide)
        self.assertNotIn('profile="persona"',pd.guide('#图片#'))
        record=dict(profile='persona',title='小雨',zh='你是邻居。',en='You live next door.',
                    facets={'character':dict(zh='用修东西表达歉意。',en='You apologize by fixing things.'),
                            'voice':dict(zh='越急越客气。',en='Politer under pressure.'),
                            'examples':dict(zh='“伞修好了。”\n“劳驾，让一让。”',en='“Fixed your umbrella.”\n“Excuse me.”'),
                            'known':dict(zh='门锁换过。',en='The lock changed.',evidence=[['第1章',10]]*2),
                            'unknown':dict(zh='新钥匙在谁手上。',en='Who has the key.'),
                            'limits':dict(zh='不替邻居开门。',en='Never open their door.')},
                    stages={'前期':None,'中期':None,'后期':dict(zh='归还钥匙。',en='Return the key.')})
        folder=Path(pd.save('text',record,dict(pd.settings(),output=str(self.home)))['saved'])
        self.assertEqual({p.name for p in folder.iterdir()},{'中文.md','English.md'})
        zh=(folder/'中文.md').read_text('utf8')
        en=(folder/'English.md').read_text('utf8')
        body=zh.split('~~~')[1]
        self.assertIn('【身份与关系】',body)
        self.assertLess(body.index('说话方式'),body.index('台词示例'))
        self.assertLess(body.index('你不知道的事'),body.index('底线'))
        self.assertNotIn('归还钥匙',body)
        self.assertIn('归还钥匙',zh)
        self.assertNotIn('第1章',body)
        self.assertEqual(en.count('Chapter 1 · 10'),1)
        self.assertNotIn('门锁',en)
        self.assertIn('What you do not know',en)
        record['facets']['limits']['zh']='越急越客气！'
        with self.assertRaisesRegex(ValueError,'重复行'):
            pd.save('text',record,pd.settings())
        record['facets']={}
        with self.assertRaisesRegex(ValueError,'character'):
            pd.novel_markdown(record,'en')

    def test_postposed_speaker(self):
        import depth,re
        text='“去吧。”小雨轻声说。“别来！”小雨听见邻居喊。“不行。”小雨说的那句话很轻。'
        quotes=list(depth.candidates(text,re.compile('小雨'),0,len(text),[],70))
        self.assertEqual([o.text for o in quotes if o.speech],['“去吧。”小雨轻声说'])
        self.assertTrue(text.startswith(quotes[0].text,quotes[0].pos))
        self.assertFalse(list(depth.candidates(text,re.compile('小雨'),5,11,[0,5],70)))

    def test_isolated_periods(self):
        path=self.home/'seasons.txt'
        path.write_text(''.join(f'第{i}章 院子\n林默说道：“{word}，我会等到天亮。”'+'风。'*200+'\n'
                       for i,word in enumerate(['春雨','夏花','冬雪'],1)),'utf8')
        key=book.scan(path,self.home,1)['book']
        text=book.read(path)
        def choose(**args):
            return book.select(path,self.home,key,['林默'],400,**args)
        for mode in ('flat','auto','adaptive','staged'):
            early,late=choose(periods=['前期','后期'],mode=mode)
            self.assertEqual(early['period'],'前期')
            self.assertIn('春雨',str(early['evidence']))
            self.assertNotIn('夏花',str(early))
            self.assertIn('冬雪',str(late['evidence']))
            self.assertTrue(all(text.startswith(row[-1],row[-2]) for row in late['evidence']))
        self.assertEqual(choose(chapters=['第2章','第2章'])[0]['chapters'],['第2章']*2)
        self.assertEqual(choose(periods=['前期'],focus=['冬雪'])[0]['scenes'],[])
        with self.assertRaises(ValueError):
            choose(periods=['前期'],at=late['anchors'][:1])
        for args in (dict(chapters=['第3章','第1章']),dict(chapters=['第7章']*2),
                     dict(span=[-1,50]),dict(periods=['前期'],span=[0,5])):
            with self.assertRaises(ValueError):
                choose(**args)
        with self.assertRaises(ValueError):
            choose(periods=['前期','后期'],at=[10])

    def test_context_clipped_at_span(self):
        path=self.home/'scene.txt'
        text='旧事。林默说：“院子里还有人吗？”次日已经失忆。'
        path.write_text(text,'utf8')
        key=book.scan(path,self.home,1)['book']
        text=book.read(path)
        lo,hi=text.index('林默'),text.index('次日')
        for args in (dict(at=[lo]),dict(focus=['院子'])):
            result=book.select(path,self.home,key,['林默'],400,span=[lo,hi],**args)[0]
            self.assertEqual(result['scenes'],[[lo,text[lo:hi]]])
        self.assertEqual(book.select(path,self.home,key,['林默'],400,span=[hi,len(text)])[0]['anchors'],[])

    def test_separate_period_card(self):
        obj=dict(title='小雨',profile='persona',period='第5章',zh='你是邻居。',en='A neighbor.',
                 facets={'character':dict(zh='会先道歉。',en='Apologize first.')})
        self.assertIn('小雨 · 第5章',pd.novel_markdown(obj,'zh'))
        self.assertIn('Chapter 5',pd.novel_markdown(obj,'en'))
        obj['stages']={'后期':dict(zh='离家',en='Leave')}
        with self.assertRaises(ValueError):
            pd.novel_markdown(obj,'zh')
        for term in ('--period','--chapters','--span','等待用户单选'):
            self.assertIn(term,pd.guide('#文本#'))

    def test_workflow(self):
        from PIL import Image,PngImagePlugin
        info=PngImagePlugin.PngInfo()
        info.add_text('workflow',json.dumps({'nodes':[{'type':'CLIPTextEncode','widgets_values':['fog, blue']}]}))
        path=self.home/'workflow.png'
        Image.new('RGB',(16,16),'red').save(path,pnginfo=info)
        d=pd.image(path)
        self.assertEqual(d['workflow_text'],['fog, blue'])
        self.assertEqual(d['palette'],['#ff0000'])
        self.assertNotIn('workflow_text',pd.image(path,dict(pd.DEFAULTS,metadata=False)))

    def test_static_video(self):
        import cv2,numpy as np
        path=self.home/'still.avi'
        w=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'MJPG'),10,(48,48))
        for _ in range(32):
            w.write(np.zeros((48,48,3),dtype=np.uint8))
        w.release()
        self.assertEqual(len(pd.video(path,0,None,8,True)['samples']),1)

    def test_video(self):
        import cv2,numpy as np
        path=self.home/'取样.avi'
        writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'MJPG'),10,(48,48))
        for i in range(20):
            writer.write(np.full((48,48,3),i*10,dtype=np.uint8))
        writer.release()
        result=pd.video(path,.5,1.5,4)
        self.assertEqual(len(result['samples']),4)
        for t,name in result['samples']:
            self.assertTrue(.5<=t<1.5)
            self.assertTrue((Path(result['directory'])/name).is_file())

if __name__=='__main__':
    unittest.main()
