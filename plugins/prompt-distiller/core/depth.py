"""Local evidence selection and contextual follow-up. Signals are retrieval hints, not diagnoses."""
import re
from bisect import bisect_right
from dataclasses import dataclass
from timeline import DIALOGUE, ACT, MOTIVE, PREFIX

# Cues diversify retrieval only. A narrator or another speaker may still be involved.
CUES = tuple(re.compile(x,re.I) for x in (
    r'害怕|恐[懼惧]|不安|[擔担]心|[緊紧]張|紧张|慌|焦[慮虑]|失去|afraid|anxious',
    r'委屈|[難难][過过]|[傷伤]心|失落|悲[傷伤]|[淚泪]|哭|哽咽|grief|wept|tears',
    r'生[氣气]|[憤愤]怒|恼|嫉妒|吃醋|怨恨|angry|jealous',
    r'欣喜|[開开]心|幸福|高[興兴]|害羞|[臉脸][紅红]|[竊窃]喜|微笑|放下心|松了口气|relief|delighted',
    r'安慰|心疼|[關关]心|照[顧顾]|[擁拥]抱|[保守][护護]|[輕轻][撫抚]|[溫温]柔|comforted',
    r'[道致]歉|原[諒谅]|後悔|后悔|愧疚|自[責责]|[彌弥][補补]|[讓让]步|apologi[sz]ed|regret',
    r'沉默|[強强]忍|故作|假[裝装]|掩[飾饰]|[迴回]避|[別别][過过]|低下[頭头]|[顫颤]抖|hesitated|pretended',
    r'心[想中底裡里]|[渴希]望|[寧宁]可|[寧宁][願愿]|想要|明明|在乎|害怕|不惜|只求|longed|wished',
    r'每[次天晚]|一向|[總总]是|[習习][慣惯]|[從从]不|向[來来]|always|usually',
    r'下[屬属]|部下|父[親亲]|母[親亲]|朋友|妹妹|哥哥|姐姐|弟弟|同事|家人|friend|mother|father',
))
REACTION=re.compile(PREFIX+r'(?:的(?=眼|心|[聲声]|[雙双]|[臉脸]))?(?:此时|此刻|似乎|[輕轻][輕轻]|微微|[終终][於于]|忽然|有些|感到|不禁|[頓顿]時|顿时|眼[眶中神]|[雙双]眼|[臉脸]上|[聲声]音|[強强]忍|忍不住|[內内]心|[開开]始|突然|依然|依旧|一[臉脸]){0,3}')
TO=re.compile(PREFIX+r'(?:[對对向跟][\u3400-\u9fff]{1,6}(?:[說说]道?|[問问]|道)|[:：][“「『"])')


DO = re.compile(PREFIX+r'(?:遞給|递给|攔住|拦住|拉住|護住|护住|扶起|摔|送給|送给|抱住|撕|放下|收拾|攙|搀|勸|劝|推開|推开|搶|抢|檢查|检查|趕上|追上|擋住|挡住|替|把|將|将|躲|藏|決意|决意|暗自|心下|心內|心内|斷然|悄悄地|每次|拒绝|发誓|發誓)')
DECISION=re.compile(r'不肯|不[願愿]|不答[应應]|拒[絕绝]|不許|不许|不必|不要|答[应應]|[愿願]意|我肯|我[來来]|我替|我幫|我帮|我[偏只]|[寧宁]可|一定|慣[於于]|[總总]是|[從从]不|每次|[決决]定|[選选][擇择]|再不|何必|情[愿願]|只求|不如|只要')
NEG=re.compile(r'不肯|不[願愿]|不答[应應]|拒[絕绝]|不要|不許|不许|再不|不必|何必')
POS=re.compile(r'答[应應]|[愿願]意|我肯|我[來来]|我替|[寧宁]可|情[愿願]|只求|只要')
REASON=re.compile(r'因[為为]|所以|倘若|要是|若是|只怕|偏偏|怎[麼么]|既然|既是|[為为]何|[為为]了|[萬万]一|免得|要不|除非')
END=re.compile(r'[。！？!?.][”」』"]?|[”」』"]')
CLOSER=re.compile('[”」』"]')
OTHER=re.compile(r'[,，.。;；]\s*[\u3400-\u9fff]{1,5}(?:[說说]道|道|說|说|問|问)[:：“"]')


@dataclass
class Observation:
    pos:int
    chapter:int
    speech:bool
    text:str
    score:int
    sign:int


# Attribute a preceding quote only with an explicit reporting verb on the same line.
BEFORE=re.compile(r'(?:“[^“”\r\n]+”|「[^「」\r\n]+」|『[^『』\r\n]+』|"[^"\r\n]+")[ \t]*$')
REPORT=re.compile(r'^[ \t]*(?:(?:微笑|笑|低[聲声]|輕聲|轻声|淡淡|冷冷|苦笑|反|平静|小声)(?:地|着|著)?){0,2}'
                  r'(?:[說说]道?|回答|答道?|[問问]道?|道|解[釋释]道?|呢喃道?|replied|asked|said)'
                  r'(?=[,，。.!?！？;；\r\n]|$)',re.I)


def candidates(text,rx,lo,hi,offsets,limit):
    seen=set()
    for m in rx.finditer(text,lo,hi):
        pos=m.start()
        lead=re.sub(r'\s+','',text[max(lo,pos-10):pos])
        if re.search(r'(?:和|与|與|从|從|希望|[覺觉]得|[認认][為为]|被|让|讓|叫|喚|唤|向|問|问|對|对|跟|告訴|告诉|不知|望著|看著|看着|聽見|听见|拉著|拉着|指著|指着|看見|看见|不知道|囑咐|嘱咐)[\u3400-\u9fff]?$',lead):
            continue
        ch=bisect_right(offsets,pos)-1
        start=max(lo,offsets[ch] if ch>=0 else lo,pos-limit)
        bound=min(hi,offsets[ch+1] if ch+1<len(offsets) else hi)
        report=REPORT.match(text[m.end():min(bound,m.end()+32)])
        if report:
            quote=BEFORE.search(text,start,pos)
            if quote:
                end=m.end()+report.end()
                phrase=text[quote.start():end]
                if 0<len(phrase)<=limit and phrase not in seen:
                    seen.add(phrase)
                    sign=-1 if NEG.search(phrase) else int(bool(POS.search(phrase)))
                    score=4+4*bool(DECISION.search(phrase))+2*bool(REASON.search(phrase))
                    yield Observation(quote.start(),ch,True,phrase,score,sign)
                continue
        stop=min(bound,pos+limit)
        raw=text[pos:stop]
        line=re.sub(r'\s+','',raw[len(m[0]):])
        spoken=DIALOGUE.match(line)
        spoken=spoken or TO.match(line)
        after=line[REACTION.match(line).end():]
        if not (spoken or DO.match(line) or ACT.match(line) or any(r.match(after) for r in CUES[:-1])):
            continue
        if spoken:
            opening=re.search(r'[“「『"]',raw)
            if opening:
                close=CLOSER.search(raw,opening.end())
                if close:
                    raw=raw[:close.end()]
        else:
            other=OTHER.search(raw)
            if other:
                raw=raw[:other.start()]
        # Avoid retaining the following speaker or unrelated action.
        if not spoken or not raw.endswith(('”','」','』','"')):
            end=END.search(raw)
            if end:
                raw=raw[:end.end()]
        phrase=re.sub(r'(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])','',raw)
        phrase=re.sub(r'\s+',' ',phrase).strip()
        if len(phrase)<10 or phrase in seen:
            continue
        seen.add(phrase)
        sign=-1 if NEG.search(phrase) else int(bool(POS.search(phrase)))
        score=(4*bool(DECISION.search(phrase))+2*bool(REASON.search(phrase))
               +bool(MOTIVE.search(phrase))+2*(18<=len(phrase)<=48)
               +2*bool(END.search(phrase))+int(bool(DO.match(line))))
        if not END.search(phrase):
            score-=3
        yield Observation(pos,ch,bool(spoken),phrase,score,sign)


def scenes(text,names,markers,focus,at,page,*,bounds=None):
    begin,end=bounds or (0,len(text))
    """Read small windows, keeping the anchor in normalized source coordinates."""
    if any(not n.strip() or len(n)>50 for n in names):
        raise ValueError('姓名不能为空或超过 50 字')
    offsets=[m[0] for m in markers]
    rows=[]
    def window(pos):
        ch=bisect_right(offsets,pos)-1
        lo=offsets[ch] if ch>=0 else 0
        hi=offsets[ch+1] if ch+1<len(offsets) else len(text)
        return ([markers[ch][1]] if ch>=0 else [])+[pos,text[max(begin,lo,pos-165):min(end,hi,pos+245)].strip()]

    if at is not None:
        for pos in dict.fromkeys(at):
            if not begin<=pos<end:
                raise ValueError('偏移超出所选正文范围')
            row=window(pos)
            if not any(name in row[-1] for name in names):
                raise ValueError('该位置附近未找到所选人物')
            rows.append(row)
        return {'names':names,'scenes':rows}
    if not focus or any(not word.strip() or len(word)>60 for word in focus):
        raise ValueError('检索词不能为空或超过 60 字')
    rx=re.compile('|'.join(map(re.escape,sorted(names,key=len,reverse=True))))
    # Rank nearby literal matches, favoring different chapters before repeats.
    words=set(focus)
    hits=[]
    for m in rx.finditer(text,begin,end):
        pos=m.start()
        row=window(pos)
        sample=row[-1]
        score=sum(word in sample for word in words)
        if not score:
            continue
        key=row[0] if len(row)==3 else pos//2000
        close=text[max(begin,pos-45):min(end,pos+90)]
        hits.append((-sum(w in close for w in words),-score,pos,key))
    # Non-overlapping windows, best hit per chapter first.
    seen=set()
    occupied={}
    first=[]
    rest=[]
    for _,_,pos,key in sorted(hits):
        slot=pos//410
        if any(abs(pos-occupied[i])<410 for i in range(slot-1,slot+2) if i in occupied):
            continue
        occupied[slot]=pos
        (rest if key in seen else first).append(pos)
        seen.add(key)
    start=(page-1)*4
    ordered=first+rest
    return {'names':names,'scenes':[window(p) for p in ordered[start:start+4]],
            'more':len(ordered)>start+4}


def terms(item):
    s=re.sub(r'[\s，,。！？“”:、.?!"]','',item.text)
    return {s[i:i+2] for i in range(2,len(s)-1)}


def retrieve(text,rx,lo,hi,offsets,markers,quota):
    width=min(130,max(36,quota//9),quota//2)
    pool=sorted(candidates(text,rx,lo,hi,offsets,width),key=lambda x:-x.score)
    if not pool:
        return []
    picked=[pool[0]]
    def fresh(o):
        return all((o.pos+len(o.text)<=p.pos or p.pos+len(p.text)<=o.pos)
                   and terms(o)!=terms(p) for p in picked)
    def value(o):
        return (o.score+3*(o.speech!=picked[0].speech)
                +2*(o.chapter!=picked[0].chapter)
                +4*abs(o.pos-picked[0].pos)/(hi-lo))
    second=max((o for o in pool if fresh(o)),key=value,default=None)
    if second:
        picked.append(second)
    # Only drill down when evidence conflicts or a modality is missing.
    left=quota-sum(len(o.text) for o in picked)
    if left>=10:
        retry=[o for o in pool if len(o.text)<=left and fresh(o)]
        conflict=next((o for o in retry if any(o.sign*p.sign<0 and
                      (terms(o)&terms(p))-{'不肯','不要','說道','说道','不愿','不願','願意','愿意','我說','我说','笑道','不必','只要'}
                      for p in picked)),None)
        extra=conflict
        if not extra and all(o.speech==picked[0].speech for o in picked):
            extra=next((o for o in retry if o.speech!=picked[0].speech and
                        (o.score>=4 or any(terms(o)&terms(p) for p in picked))),None)
        if not extra and not any(DECISION.search(o.text) for o in picked):
            extra=next((o for o in retry if DECISION.search(o.text)),None)
        if extra:
            picked.append(extra)
    # Spend remaining first-pass space on different emotional and social contexts.
    # An additional passage must cover a cue not yet seen in this phase.
    missing=[r for r in CUES if not any(r.search(p.text) for p in picked)]
    left=quota-sum(len(p.text) for p in picked)
    while missing and left>=10:
        options=[]
        for o in pool:
            if len(o.text)>left or not END.search(o.text):
                continue
            hits=[r for r in missing if r.search(o.text)]
            if not hits:
                continue
            quality=(3*len(hits)+2*all(o.chapter!=p.chapter for p in picked)
                     +bool(REASON.search(o.text))+min(len(o.text),45)/45)
            options.append((quality,o,hits))
        best=next(((o,hits) for _,o,hits in sorted(options,key=lambda item:-item[0]) if fresh(o)),None)
        if not best:
            break
        o,hits=best
        picked.append(o)
        left-=len(o.text)
        missing=[r for r in missing if r not in hits]
    return [([markers[o.chapter][1]] if o.chapter>=0 else [])+[o.pos,o.text]
            for o in sorted(picked,key=lambda o:o.pos)]
