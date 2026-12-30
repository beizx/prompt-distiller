"""Plain-text import and bounded, traceable samples. Never executes embedded content."""
import collections
import math
import re
import zipfile
from xml.etree import ElementTree

LIMIT=64*1024**2
GOALS={'auto':'按本次要求','persona':'人物与关系','style':'文风仿写','dialogue':'对白与语气','outline':'叙事结构'}

def docx(path):
    with zipfile.ZipFile(path) as z:
        try:
            entry=z.getinfo('word/document.xml')
        except KeyError:
            raise ValueError('DOCX 缺少正文') from None
        if entry.file_size>LIMIT:
            raise ValueError('DOCX 正文解压超过 64 MiB')
        xml=z.read(entry)
    if b'<!DOCTYPE' in xml.replace(b'\0',b'').upper():
        raise ValueError('不支持带有 DTD 的文档')
    root=ElementTree.fromstring(xml)
    parts=[]
    # Include paragraphs in tables in document order. Ignore field codes, deleted text and links.
    for p in root.iter():
        if p.tag.rsplit('}',1)[-1]!='p':
            continue
        text=[]
        for child in p.iter():
            kind=child.tag.rsplit('}',1)[-1]
            if kind=='t':
                text.append(child.text or '')
            elif kind in ('br','cr','tab'):
                text.append('\t' if kind=='tab' else '\n')
        if text:
            parts.append(''.join(text))
    return '\n'.join(parts)

def pdf(path):
    try:
        import pymupdf
    except ImportError:
        raise ValueError('PDF 文本提取需要安装 pymupdf') from None
    with pymupdf.open(path,filetype='pdf') as doc:
        if doc.needs_pass:
            raise ValueError('PDF 加密，请提供已解密的副本')
        pages=[]
        size=0
        for page in doc:
            text=page.get_text('text',sort=True)
            size+=len(text)
            if size>LIMIT:
                raise ValueError('PDF 正文过长，请分卷')
            pages.append(text)
    if not any(p.strip() for p in pages):
        raise ValueError('PDF 未提取到文字，扫描件需先 OCR')
    return '\f'.join(pages)

STAMP=r'(?:(?:\d{1,3}):)?[0-5]\d:[0-5]\d[,.]\d{3}'
INTERVAL=re.compile(r'^('+STAMP+r')\s*-->\s*('+STAMP+r')(?:\s+.*)?$')

def seconds(time):
    value=0
    for piece in time.replace(',','.').split(':'):
        value=value*60+float(piece)
    return round(value,3)

def subtitles(path,start=0,end=math.inf):
    if path.suffix.lower() not in ('.srt','.vtt') or path.stat().st_size>8*1024**2:
        raise ValueError('请使用 8 MiB 以内的 SRT 或 WebVTT 字幕')
    import html
    buf=path.read_bytes()
    try:
        raw=buf.decode('utf-16' if buf.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
    except UnicodeDecodeError:
        raw=buf.decode('gb18030')
    rows=[]
    valid=False
    for block in re.split(r'\n[ \t]*\n',raw.replace('\r\n','\n').replace('\r','\n')):
        lines=block.strip().splitlines()
        if not lines or lines[0].startswith(('NOTE ','STYLE','REGION')):
            continue
        for idx,line in enumerate(lines[:2]):
            m=INTERVAL.fullmatch(line.strip())
            if m:
                lo,hi=map(seconds,m.groups())
                text=html.unescape(re.sub(r'<[^>\n]{1,160}>','',' '.join(lines[idx+1:]))).strip()
                if text and hi>lo:
                    valid=True
                    if lo<end and hi>start:
                        rows.append([max(start,lo),min(end,hi),text])
                break
    if not valid:
        raise ValueError('字幕没有有效时间段')
    return sorted(rows,key=lambda x:x[0])

def overview(text,budget,*,focus=None,span=None,page=1,dialogue=False,pdf_pages=False):
    """Offsets refer to book.read's normalized text. No whole-book quotes in results."""
    lo,hi=span or (0,len(text))
    if not 0<=lo<hi<=len(text) or not 1<=page<=1000:
        raise ValueError('正文范围或页码无效')
    segment=text[lo:hi]
    marks=collections.Counter(re.findall(r'[。?!…;，,、：:.]',segment))
    lengths=collections.Counter()
    for match in re.finditer(r'[^。!?….\n]+',segment):
        size=len(match[0].strip())
        if size:
            lengths[min(size,501)]+=1
    sentences=sum(lengths.values())
    quoted=sum(len(m[1]) for m in re.finditer(r'[“「『"]([^”」』"\n]{1,1200})[”」』"]',segment))
    stats={'range':[lo,hi],'characters':hi-lo,'paragraphs':sum(1 for _ in re.finditer(r'(?m)^[ \t]*\S',segment)),
           'sentence_units':sentences,'short_pct':round(100*sum(n for k,n in lengths.items() if k<=12)/max(1,sentences),1),
           'quoted_pct':round(100*quoted/len(segment),1),'punctuation':dict(marks)}
    if focus or dialogue:
        if focus and (len(focus)>8 or any(not v.strip() or len(v)>60 for v in focus)):
            raise ValueError('最多 8 个关键词，每个 1–60 字')
        pattern='|'.join(map(re.escape,focus)) if focus else r'[“「『"]|^[^\n:]{1,25}:\s*'
        width=min(240,budget//2)
        count=min(12,budget//width)
        windows=[]
        after=lo
        for hit in re.compile(pattern,re.M).finditer(text,lo,hi):
            if hit.start()<after:
                continue
            begin=max(lo,after,min(hi-width,hit.start()-width//3))
            after=min(hi,begin+width)
            windows.append((begin,after))
            if len(windows)>page*count:
                break
        stats['has_more']=len(windows)>page*count
        windows=windows[(page-1)*count:page*count]
    else:
        if page!=1:
            raise ValueError('翻页请选择关键词或对白')
        n=min(7,max(2,budget//250))
        width=budget//n
        windows=[(lo,hi)] if hi-lo<=budget else [
            (i,i+width) for i in (lo+round((hi-lo-width)*k/(n-1)) for k in range(n))]
    stats['samples']=[{'offset':a,'text':text[a:b],**({'page':text.count('\f',0,a)+1} if pdf_pages else {})}
                      for a,b in windows]
    return stats
