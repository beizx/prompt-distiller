"""Local novel indexing. Keep the text out of the chat and out of the index."""
import collections
import hashlib
import json
import math
import posixpath
import re
import unicodedata
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

LIMIT = 64 * 1024 * 1024


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'head'):
            self.skip += 1
        if tag in ('p','br','div','h1','h2','li'):
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script','style','head') and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def epub(path):
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist()) > LIMIT:
            raise ValueError('EPUB 解压总量超过 64 MiB，请按卷拆分')
        def xml(name):
            data = z.read(name)
            if b'<!ENTITY' in data.upper():
                raise ValueError('不支持带实体声明的 EPUB')
            return ET.fromstring(data)
        package = xml('META-INF/container.xml').find('.//{*}rootfile').attrib['full-path']
        opf = xml(package)
        items = {el.get('id'): el.get('href') for el in opf.findall('.//{*}item')}
        budget = LIMIT
        for item in opf.findall('.//{*}itemref'):
            href = unquote(items[item.get('idref')].split('#')[0])
            name = posixpath.normpath(posixpath.join(posixpath.dirname(package), href))
            budget -= z.getinfo(name).file_size
            if budget < 0:
                raise ValueError('EPUB 阅读顺序重复过多')
            doc = PlainText()
            doc.feed(z.read(name).decode('utf-8-sig'))
            doc.close()
            yield ''.join(doc.parts)


def read(path):
    if path.stat().st_size > LIMIT:
        raise ValueError('单卷上限为 64 MiB')
    import material
    ext=path.suffix.lower()
    if ext=='.docx':
        raw=material.docx(path)
    elif ext=='.pdf':
        raw=material.pdf(path)
    elif ext in ('.srt','.vtt'):
        raw='\n'.join(line for _,_,line in material.subtitles(path))
    elif ext=='.epub':
        raw = '\n'.join(epub(path))
    elif path.suffix.lower() in ('.txt','.md','.markdown'):
        b = path.read_bytes()
        if b.startswith((b'\xff\xfe', b'\xfe\xff')):
            raw = b.decode('utf-16')
        else:
            try:
                raw = b.decode('utf-8-sig')
            except UnicodeDecodeError:
                raw = b.decode('gb18030')
    else:
        raise ValueError('请指定 TXT、Markdown、EPUB、DOCX、文字 PDF、SRT 或 VTT 文件')
    text = unicodedata.normalize('NFKC',raw).replace('•','·').replace('・','·')
    if not text.strip():
        raise ValueError('未读到正文')
    return text


# Prefer grammatical name slots over frequent arbitrary substrings.
VERBS = r'低声说|轻声说|说道|问道|回答|答道|喊道|笑道|冷笑|摇头|点头|回头|沉默|转身|皱眉|开口|走进|望着|看着|看向|拒绝|决定|坚持|选择|解释|反问|打断|提醒|叹|笑|哭|说|问|答|道|喊|想|叫|怒|骂|抬|推开|站起|握紧|盯着|听见|发现|忽然|突然|并没有|没有|总是|从不|习惯|忍不住|不愿|的声音|的眼睛|的脸|的手|的心'
CJK = r'\u3400-\u9fff'
ACTION = re.compile(r'(['+CJK+r'·]{2,16}?)(?:也|却|又|就|只|才|便|慢慢|轻轻|冷冷地|低声|轻声|笑着|平静地|缓缓地?)?(?:'+VERBS+r')')
CALL = re.compile(r'(?:名叫|人称|我叫|本名|我是|叫做)(['+CJK+r'·]{2,10})(?=[,。!?:”」』\s])')
WEST = re.compile(r"\b([A-Z][a-zA-Z'-]{1,20}(?: [A-Z][a-zA-Z'-]{1,20})?)\s+(?:said|asked|whispered|replied|smiled|refused|shouted|nodded|turned|looked|laughed|thought|cried|answered|walked|decided)\b")
BAD = set('自己 对方 众人 所有人 他们 她们 我们 你们 此时 这时 但是 然后 于是 只是 一直 仿佛 大家 什么 为什么 怎么 那个 这个 这样 那样 这才 一个人 那人 男人 女人 少年 少女 一个 孩子 有人 没人 终于 突然 不知 听到 看到 知道 不知道 听他 听她 听说 据说 只见 心里 心中 见状 根本 立刻 如果 最后 还是 不由 继续 笑着 轻轻 缓缓 连忙 急忙 大声 低声 冷冷 淡淡 轻声 好像 似乎 是否 马上 He She They The You We It That But Then This'.split())
PREFIX = re.compile('^(?:此时|于是|只见|忽然|那时|这时|随后|然而|接着|站在一旁的|一旁的|听到|看见|听见|只有|可怜的|年轻的|那个|但是|不过|终于|可|而|但|让|对|向|被|见|连|和|跟|据|当|是|问|听|从|给|跟着|原来)')
TRANSLIT = set('阿艾爱埃安昂奥澳巴芭贝蓓柏波博勃布达大戴丹德迪蒂丁杜多尔厄恩法菲芬弗福夫盖格古哈海汉赫亨华霍基吉杰金卡凯科克库拉莱兰朗劳雷蕾丽莉利里理琳林卢鲁路露罗洛玛马麦迈梅米密姆穆娜纳奈尼妮诺欧帕佩皮普齐琼瑞赛萨塞森莎珊沙史斯苏索塔泰特提托汤维威薇文沃乌西希夏谢辛雅亚伊依以约尤泽詹查泽奇娅伦敦嘉加冈蒙叶涅安娜瑟洁瓦曼奎雷切肖杰捷亚歷歷亞羅麗爾愛馬凱蘇維')
ALT = [*('艾爱埃哀','阿啊','丽莉俐利黎里璃理梨麗','尔耳迩爾','斯丝思司絲','卡喀','亚雅娅亞婭','凯凱恺','克柯','安庵','德得','蕾雷','莎沙纱','娜纳那','兰兰岚蘭','尼妮倪','薇维威韦維','伊依衣','琳林霖','罗洛萝羅','苏蘇','杰傑捷','姆穆','玛马馬瑪','赛塞','弗佛','特忒','奎奎','菲斐','西希曦','布卜','约約','达達','汉漢','梅玫','贝貝','露路','蒂迪狄','珊姗','辛欣','姆木','恩嗯','约尤','詹占','欧歐','汤湯','乔喬','查察','麦麥')]
SOUNDS = str.maketrans({c:g[0] for g in ALT for c in g})


def clean(s):
    while len(s)>3:
        trimmed = PREFIX.sub('',s,1)
        if trimmed == s or len(trimmed)<2:
            break
        s = trimmed
    if s in BAD or s[0] in '是我你他她它谁这那把在已很不有正都又去就让当还没也便被的从以只向':
        return
    if any(x in s for x in '了吗呢着之地得跟和却又让在把被正很对') or s.endswith(('的','也','就','才','便','并','要','竟','是','想','不','还','忽','轻','声','笑','低','然')):
        return
    if '·' in s:
        if all(1 <= len(t) <= 7 for t in s.split('·')):
            return s
    elif len(s)<=4 or (len(s)<=8 and sum(c in TRANSLIT for c in s)>=len(s)-1):
        return s


def candidate_counts(text):
    counts = collections.Counter()
    for pattern in (ACTION,CALL,WEST):
        for m in pattern.finditer(text):
            raw = m[1]
            if pattern is WEST:
                name = None if raw in BAD else raw
            else:
                name = clean(raw)
            if name:
                counts[name] += 1
    return counts


def near(a,b):
    a,b = [s.replace('·','').replace(' ','').lower().translate(SOUNDS) for s in (a,b)]
    if a==b:
        return '近音'
    if min(len(a),len(b))<3 or abs(len(a)-len(b))>1:
        return
    if not all(s.isascii() or sum(c in TRANSLIT for c in s)>=len(s)-1 for s in (a,b)):
        return
    if len(a)==len(b) and sum(x!=y for x,y in zip(a,b))==1:
        return '近形'
    short,long = sorted((a,b),key=len)
    if any(long[:j]+long[j+1:]==short for j in range(len(long))):
        return '增减字'


def index(text):
    counts = candidate_counts(text)
    # One pass for literal frequencies; prefer longer names with the same prefix.
    names = [s for s,n in counts.most_common(240) if n>=2 or len(text)<30000 or '·' in s]
    if not names:
        names = list(dict(counts.most_common(24)))
    if not names:
        return []
    pattern = re.compile('|'.join(map(re.escape, sorted(names,key=len,reverse=True))))
    hits = collections.Counter()
    regions = collections.defaultdict(set)
    pairs = set()
    prev = None
    for m in pattern.finditer(text):
        s=m[0]
        hits[s]+=1
        regions[s].add(m.start()*12//len(text))
        if prev and prev[0]!=s and m.start()-prev.end()<=30:
            gap=text[prev.end():m.start()]
            if not re.search(r'[。!?\n]',gap):
                pairs.add(frozenset((s,prev[0])))
        prev=m
    names = sorted((s for s in names if hits[s]),key=lambda s:(
        counts[s]*2+math.log2(hits[s]+1)+len(regions[s]), len(s)),reverse=True)
    rows=[]
    for i,s in enumerate(names):
        row={'id':i+1,'name':s,'mentions':hits[s],'cues':counts[s]}
        aliases=[]
        for j,t in enumerate(names[:80]):
            if s==t or frozenset((s,t)) in pairs:
                continue
            reason=near(s,t)
            if reason:
                aliases.append(f'{j+1} {t}({reason})')
        if aliases:
            row['check']=aliases[:3]
        rows.append(row)
    return rows


def scan(path,cache,page):
    text=read(path)
    digest=hashlib.sha256(text.encode()).hexdigest()
    target=cache/('v1-'+digest+'.json')
    if target.is_file():
        rows=json.loads(target.read_text('utf8'))
    else:
        rows=index(text)
        cache.mkdir(parents=True,exist_ok=True)
        from tempfile import NamedTemporaryFile
        with NamedTemporaryFile('w',dir=cache,delete=False,encoding='utf8') as f:
            json.dump(rows,f,ensure_ascii=False)
        Path(f.name).replace(target)
    return {'book':digest[:16],'chars':len(text),'total':len(rows),'page':page,
            'people':rows[(page-1)*12:page*12]}


def sample(text, names, budget):
    # Sample across the whole timeline. Score dialogue and decisions above bare mentions.
    if not names or any(not n.strip() or len(n)>50 for n in names):
        raise ValueError('姓名不能为空或超过 50 字')
    rx=re.compile('|'.join(map(re.escape,sorted(names,key=len,reverse=True))))
    slots=max(2,budget//180)
    width=budget//slots
    best={}
    seen=set()
    for m in rx.finditer(text):
        pos=m.start()
        begin=max(0,pos-width//3)
        snippet=text[begin:begin+width]
        key=text[max(pos-10,0):pos+40]
        if key in seen:
            continue
        seen.add(key)
        after=text[m.end():m.end()+36]
        score=(3*bool(re.match(VERBS,after))+2*bool(re.search('[“”「」"]',after))+
               4*bool(re.search('拒绝|决定|坚持|选择|总是|从不|习惯|宁可|绝不|不愿|答应|偏偏|保护|害怕|拒絕|refused|decided',after)))
        region=pos*slots//len(text)
        if region not in best or score>best[region][0]:
            best[region]=(score,begin,snippet)
    result=[]
    end=0
    for k in sorted(best):
        _,start,excerpt=best[k]
        if start<end:
            excerpt=excerpt[end-start:]
            start=end
        if excerpt:
            result.append([start,excerpt])
            end=start+len(excerpt)
    if not result:
        raise ValueError('正文未找到 '+names[0])
    return {'names':names,'excerpts':result}


def select(path,cache,book,groups,budget,mode='auto',*,focus=None,at=None,page=1,periods=None,chapters=None,span=None):
    import timeline
    text=read(path)
    digest=hashlib.sha256(text.encode()).hexdigest()
    if digest[:16]!=book:
        raise ValueError('书籍已变更，请重新扫描和选择')
    rows=json.loads((cache/('v1-'+digest+'.json')).read_text('utf8'))
    table={str(r['id']):r['name'] for r in rows}
    selected=set()
    result=[]
    staged=mode in ('adaptive','staged') or (mode=='auto' and len(text)>=3600)
    followup=focus is not None or at is not None
    if page<1 or (page!=1 and not focus):
        raise ValueError('补读页码从 1 开始，翻页需指定 --focus')
    scoped=any(x is not None for x in (periods,chapters,span))
    markers=timeline.chapters(text) if staged or followup or scoped else []
    windows=timeline.windows(text,markers,periods,chapters,span) if scoped else []
    if at is not None and len(windows)>1:
        raise ValueError('回查偏移时请指定单个时期')
    for group in groups:
        names=[table[s] if s.isdecimal() else s for s in group.split('+')]
        if selected.intersection(names):
            raise ValueError('人物重复，请检查分组')
        selected.update(names)
        if scoped:
            for window in windows:
                result.append(timeline.selected(text,names,markers,window,budget,mode,focus,at,page))
        elif followup:
            from depth import scenes
            result.append(scenes(text,names,markers,focus,at,page))
        elif staged:
            result.append(timeline.summarize(text,names,budget,markers,adaptive=mode!='staged'))
        else:
            result.append(sample(text,names,budget))
    return result
