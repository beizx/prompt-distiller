import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins/prompt-distiller/core'))
import pd, precision, reviewer, visual

class PrecisionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.s=dict(pd.DEFAULTS,output=tmp.name,local_loras=False)
        self.card=dict(title='test',en='{{subject}}',variables={'subject':'cat'},zh='猫',
                       style='gouache',style_zh='水粉',subject='cat',subject_zh='猫',
                       composition='on left',composition_zh='左侧')

    def test_scopes(self):
        for scope,text,excluded in [('style','gouache','cat'),('character','cat','gouache')]:
            p=Path(pd.save('image',dict(self.card,scope=scope),self.s)['saved'])
            self.assertEqual((p/'en.txt').read_text('utf8'),text)
            self.assertNotIn(excluded,(p/'prompt.json').read_text('utf8'))
            self.assertNotIn(excluded,reviewer.draft(precision.prepare(dict(self.card,scope=scope),self.s)))
        with self.assertRaises(ValueError):
            precision.prepare(dict(self.card,scope='character',subject=''),self.s)

    def test_models(self):
        for model,start in [('moss','gouache'),('krea2','{{subject}}'),('sdxl','{{subject}}')]:
            data=precision.prepare(dict(self.card,target_model=model,scope='replace'),self.s)
            prompt=precision.compile_prompt(data)
            self.assertTrue(prompt.startswith(start))
            self.assertNotIn('on left',prompt)
        with self.assertRaises(ValueError):
            pd.validate(dict(self.s,target_model='not-a-model'))

    def test_inventory(self):
        loras=self.root/'models/loras'
        loras.mkdir(parents=True)
        for name in ('moss-x','krea_2-s','unknown','krea2-moss'):
            (loras/(name+'.safetensors')).touch()
        with patch.dict(os.environ,COMFYUI_ROOT=str(self.root)):
            self.assertEqual([x['file'] for x in precision.candidates('krea2')],['krea_2-s.safetensors'])

    def test_privacy(self):
        text=reviewer.draft(dict(self.card,metadata='hidden',image_b64='hidden',observed='hidden'))
        self.assertNotIn('hidden',text)
        for item in ('https://example.com','data:image/png;base64,xx','C:/private/file'):
            with self.assertRaises(ValueError):
                reviewer.draft(dict(self.card,zh=item))
        with patch.object(reviewer,'review',side_effect=AssertionError):
            pd.save('image',self.card,dict(self.s,bailian_review=True))

    def test_timeout(self):
        with patch.object(reviewer,'credentials',return_value=('https://example.com','testkey')), patch('urllib.request.build_opener') as op:
            op.return_value.open.side_effect=TimeoutError('testkey')
            with self.assertRaisesRegex(ValueError,'保留本地草稿'):
                reviewer.review(self.card)
            op.return_value.open.assert_called_once()

    def test_drift(self):
        a=Image.new('RGB',(90,90),'black')
        b=a.copy()
        b.paste('white',(0,0,30,30))
        delta=visual.compare(visual.measure(a),visual.measure(b))
        self.assertIn('左上相对过亮',''.join(delta['adjustments']))
        self.assertIn('fine_contrast',delta['delta'])
