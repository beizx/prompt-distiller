import json,os,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins/prompt-distiller/core'))
import reviewer,pd

class Providers(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(reviewer.model_id('bailian',''),'deepseek-v4.1-flash-1214')
        self.assertEqual(pd.validate(dict(pd.DEFAULTS,review_model='qwen-plus'))['review_model'],'qwen-plus')
        for name,model in [('bad',''),('custom',''),('openai','sk-not-a-model'),('gemini','a\nb')]:
            with self.assertRaises(ValueError):
                reviewer.model_id(name,model)

    def test_routes(self):
        for provider,(_,model,env,url) in reviewer.PROVIDERS.items():
            url=url or 'https://example.org/v1/chat/completions'
            with self.subTest(provider=provider),patch.dict(os.environ,{env:'mock-key', 'PD_REVIEW_URL':url},clear=True),patch('urllib.request.build_opener') as op:
                claude=provider=='anthropic'
                response={'content':[{'type':'text','text':'OK'}]} if claude else {'choices':[{'message':{'content':'OK'}}]}
                op.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(response).encode()
                result=reviewer.review(dict(en='cat',zh='猫',observed='PRIVATE'),provider,model or 'example')
                self.assertEqual(result['suggestions'],'OK')
                req=op.return_value.open.call_args.args[0]
                self.assertNotIn(b'PRIVATE',req.data)
                self.assertNotIn(b'mock-key',req.data)
                self.assertEqual(req.get_header('X-api-key' if claude else 'Authorization'),'mock-key' if claude else 'Bearer mock-key')
                self.assertEqual(req.full_url,url if provider!='bailian' else 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions')
                body=json.loads(req.data)
                self.assertEqual('system' in body,claude)
                self.assertEqual('enable_thinking' in body,provider=='bailian')

    def test_isolation(self):
        with patch.dict(os.environ,{'DASHSCOPE_API_KEY':'ali-only'},clear=True):
            for provider in reviewer.PROVIDERS:
                if provider!='bailian':
                    with self.assertRaises(ValueError):
                        reviewer.connection(provider)
            for url in ['http://example.org/chat/completions','https://user@host/chat/completions','https://host/other']:
                os.environ['PD_REVIEW_URL']=url
                with self.assertRaises(ValueError):
                    reviewer.connection('custom')
            os.environ['PD_REVIEW_URL']='http://localhost:1234/v1/chat/completions'
            self.assertEqual(reviewer.connection('custom')[1],'')
