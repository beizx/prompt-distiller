"""Run with the original Gutenberg #24264 and an installed or local pd.py."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import tiktoken

p=argparse.ArgumentParser()
p.add_argument('novel',type=Path)
p.add_argument('cli',type=Path)
p.add_argument('report',type=Path)
a=p.parse_args()
sys.path.insert(0,str(a.cli.resolve().parent))
import book
import timeline


def run(*args):
    return subprocess.check_output([sys.executable,'-B','-X','utf8',str(a.cli),*args]).decode().strip()


enc=tiktoken.get_encoding('o200k_base')
def count(s):
    return len(enc.encode_ordinary(s))


scan=run('scan',str(a.novel))
info=json.loads(scan)
ids={r['name']:str(r['id']) for r in info['people']}
text=book.read(a.novel)
assert len(timeline.chapters(text))==120
params=['select',str(a.novel),info['book'],ids['寶玉'],ids['黛玉']]
old=run(*params,'--mode','flat')
new=run(*params,'--mode','staged')
deep=run(*params,'--mode','adaptive')
parsed=json.loads(deep)
assert all(len(x['stages'])==3 for x in parsed)
for x in parsed:
    for phase in x['stages'].values():
        for _,pos,snip in phase['evidence']:
            assert text.startswith(x['names'][0],pos)
            assert ''.join(snip.split()) in ''.join(text[pos:pos+180].split())
stats=dict(chars=len(text),full_tokens=count(text),scan=count(scan),flat=count(old),staged=count(new),
           adaptive=count(deep),book=info['book'],ids=ids)
a.report.write_text(json.dumps(dict(stats=stats,people=parsed),ensure_ascii=False,indent=2),'utf8')
print(stats)
print('Adaptive vs staged, with scan: %.1f%%'%((1-(count(deep)+count(scan))/(count(new)+count(scan)))*100))
