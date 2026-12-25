"""Timeline extraction over normalized source offsets. No model or network calls."""
from bisect import bisect_right
import re

HEADING = re.compile(
    r'(?im)^[ \t]*(第[ \t]*[零〇一二三四五六七八九十百千万兩两\d]+[ \t]*[回章節节]|'
    r'chapter[ \t]+(?:\d+|[ivxlcdm]+))(?=[\s.:、—-]|$)[^\r\n]{0,85}\r?$')
PHASES = ('前期','中期','后期')
PREFIX = r'^(?:(?:忙|便|又|卻|却|只|也|才|遂|連忙|连忙|忽然|趕忙|赶忙|低聲|低声|輕聲|轻声|冷冷|冷笑|苦笑|含笑|笑著|笑着|搖頭|摇头|哭著|哭着|正色|心中|心里|心裡|笑|點頭|点头|答|問|问|回|嘆|叹|大聲|大声|轉身|转身|聽了|听了|聽說|听说|听說|說著|说着|含淚|含泪|起身|就|怒|哭|悄悄|慢慢|向前)){0,4}'
DIALOGUE = re.compile(PREFIX+r'(?:說道|说道|道|說|说|答|問|问|喊|叫|嘆|叹|笑|想|said|asked|replied|whispered|shouted)\s*[:：,"“「『]',re.I)
ACT = re.compile(PREFIX+r'(?:搖頭|摇头|轉身|转身|冷笑|大哭|心想|心中|心里|心裡|堅持|坚持|拒[绝絕]|[決决]定|選擇|选择|不肯|暗想|想著|想着|refused|decided|turned|說[了完]|说[了完]|點頭|点头|走進|走进|從不|从不|總是|总是|選擇|笑了|開口|开口|問了|问了)',re.I)
MOTIVE = re.compile(r'寧可|宁可|情願|情愿|不肯|不愿|不願|偏要|發誓|发誓|從不|从不|總是|总是|豈肯|怎肯|絕不|决不|無論|无论|再也|不得不|不如|只怕|我只|決意|心想|寧死|rather|never',re.I)
END = re.compile(r'''[。！？!?]+[”」』"']?|[.](?=\s|$)|[”」』]''')
SPACE = re.compile(r'(?<=[\u3400-\u9fff，。！？“”])\s+(?=[\u3400-\u9fff，。！？“”])')


def chapters(text):
    markers=[]
    for m in HEADING.finditer(text):
        label=m[1].strip()
        if markers and markers[-1][1]==label:
            continue
        markers.append((m.start(),label))
    # Partial tables of contents or isolated headings make unreliable boundaries.
    if (len(markers)<3 or markers[0][0]>len(text)*.18 or
            markers[-1][0]<len(text)*.55):
        return []
    return markers


def boundaries(text,markers):
    offsets=[m[0] for m in markers]
    if markers:
        idx=[0,len(markers)//3,2*len(markers)//3,len(markers)]
        bounds=[offsets[i] for i in idx[:-1]]+[len(text)]
    else:
        bounds=[0,len(text)//3,2*len(text)//3,len(text)]
    return bounds


def windows(text,markers,periods,chapters_arg,span):
    """All ranges are half-open in normalized source coordinates."""
    if sum(x is not None for x in (periods,chapters_arg,span))!=1:
        raise ValueError('请选择一种时期范围')
    if span is not None:
        lo,hi=span
        if not 0<=lo<hi<=len(text):
            raise ValueError('字符范围超出正文或为空')
        return [(f'字符{lo}–{hi}',lo,hi)]
    if chapters_arg is not None:
        indices=[]
        for label in chapters_arg:
            matches=[i for i,(_,name) in enumerate(markers) if name==label]
            if len(matches)!=1:
                raise ValueError('无法唯一定位 '+label+'，请用原章名或 --span 指定字符范围')
            indices.append(matches[0])
        a,b=indices
        if b<a:
            raise ValueError('章节顺序有误')
        return [('–'.join(dict.fromkeys(chapters_arg)),markers[a][0],
                 markers[b+1][0] if b+1<len(markers) else len(text))]
    if not periods or set(periods)-set(PHASES):
        raise ValueError('时期可选前期、中期、后期')
    bounds=boundaries(text,markers)
    return [(label,bounds[i],bounds[i+1]) for i,label in enumerate(PHASES) if label in periods]


def selected(text,names,markers,window,budget,mode,focus,at,page):
    from depth import retrieve,scenes
    label,lo,hi=window
    if any(not n.strip() or len(n)>50 for n in names):
        raise ValueError('姓名不能为空或超过 50 字')
    result={'names':names,'period':label,'span':[lo,hi]}
    offsets=[m[0] for m in markers]
    if markers:
        a=bisect_right(offsets,lo)-1
        b=bisect_right(offsets,hi-1)-1
        if a>=0:
            result['chapters']=[markers[a][1],markers[b][1]]
    if focus is not None or at is not None:
        return {**result,**scenes(text,names,markers,focus,at,page,bounds=(lo,hi))}
    rx=re.compile('|'.join(map(re.escape,sorted(names,key=len,reverse=True))))
    first=rx.search(text,lo,hi)
    if first is None:
        return dict(result,evidence=[],anchors=[])
    result['anchors']=[first.start(),max(text.rfind(n,lo,hi) for n in names)]
    if mode=='flat':
        from book import sample
        result['evidence']=[[lo+pos,phrase] for pos,phrase in sample(text[lo:hi],names,budget)['excerpts']]
    else:
        picker=extract if mode=='staged' else retrieve
        result['evidence']=picker(text,rx,lo,hi,offsets,markers,budget)
    return result


def summarize(text,names,budget,markers,adaptive=False):
    if adaptive:
        from depth import retrieve
    if any(not n.strip() or len(n)>50 for n in names):
        raise ValueError('姓名不能为空或超过 50 字')
    rx=re.compile('|'.join(map(re.escape,sorted(names,key=len,reverse=True))))
    offsets=[m[0] for m in markers]
    bounds=boundaries(text,markers)
    phases={}
    for i,label in enumerate(PHASES):
        lo,hi=bounds[i:i+2]
        period=[markers[bisect_right(offsets,x)-1][1] for x in (lo,hi-1)] if markers else [lo,hi]
        spans=(retrieve if adaptive else extract)(text,rx,lo,hi,offsets,markers,budget//3)
        phases[label]={'range':period,'evidence':spans}
    first=rx.search(text)
    if not first:
        raise ValueError('正文未找到 '+names[0])
    result={'names':names,'by':'章节' if markers else '字符','stages':phases}
    if adaptive:
        result['anchors']=[first.start(),max(text.rfind(n) for n in names)]
    return result


def extract(text,rx,lo,hi,offsets,markers,quota):
    # One candidate per block, then diversify the top hits by chapter and timing.
    count=max(1,quota//180)
    width=min(142,quota//count)
    best={}
    for m in rx.finditer(text,lo,hi):
        pos=m.start()
        chapter=bisect_right(offsets,pos)-1
        stop=min(hi,offsets[chapter+1] if chapter+1<len(offsets) else hi,pos+width)
        raw=text[pos:stop]
        clause=re.sub(r'\s+','',text[m.end():stop])
        dialogue=bool(DIALOGUE.match(clause))
        action=bool(ACT.match(clause))
        first_line=re.split(r'[。”!?！？]',clause,1)[0]
        score=6*dialogue+3*action+4*bool(MOTIVE.search(first_line[:55]))
        if not (dialogue or action):
            continue
        if len(raw)<48:
            score-=4
        # Trim at sentence boundaries, without returning context from the next chapter.
        ends=[match.end() for match in END.finditer(raw) if match.end()>=width*.48]
        if ends:
            raw=raw[:ends[0]]
            score+=1
        # Do not include a second speaker after a complete direct quote.
        close=re.search(r'[”」』"]',raw[raw.find('“')+1:]) if '“' in raw else None
        if dialogue and close:
            raw=raw[:raw.find('“')+1+close.end()]
        if len(raw)<19:
            score-=3
        snippet=SPACE.sub('',raw).strip()
        snippet=re.sub(r'\s+',' ',snippet)
        slot=(pos-lo)*count*6//(hi-lo)
        if slot not in best or score>best[slot][0]:
            best[slot]=(score,pos,chapter,snippet,len(raw))
    results=[]
    occupied=set()
    keys=set()
    for slot,(score,pos,ch,s,n) in sorted(best.items(),key=lambda pair:-pair[1][0]):
        if len(results)>=count:
            break
        key=s[:38]
        if key in keys or any(start<pos+n and pos<end for start,end,_ in results):
            continue
        region=slot//6
        if region in occupied and any(k//6 not in occupied and v[0]>=3 for k,v in best.items()):
            continue
        if score<1:
            continue
        occupied.add(region)
        keys.add(key)
        item=[markers[ch][1],pos,s] if ch>=0 else [pos,s]
        results.append((pos,pos+n,item))
    return [row for _,_,row in sorted(results)]
