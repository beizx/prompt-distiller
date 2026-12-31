"""Per-request imitation strength, never a measured score or sampler weight."""
import re
import unicodedata

NOUN={'novel':'原文','text':'原文','image':'原图','video':'原视频'}
FOCUS={
    'text':{'文风':'writing style','语气':'tone','人物':'characterization','叙事':'narration','对白':'dialogue'},
    'image':{'画风':'style','构图':'composition','角色':'character','配色':'palette','光影':'lighting'},
    'video':{'画风':'style','运镜':'camera work','节奏':'pacing','动作':'action','构图':'composition'},
}
CUE=(r'相似(?:度)?|近似(?:度)?|模仿(?:度|程度)?|仿照|还原(?:度|程度|原图|原片|原视频|画风|文风)|复刻(?:度)?|复现度|'
     r'一致度|雷同度|(?:接近|贴近)(?:度|原图|原文|原片|原作|参考|原视频|一点|一些|$)|尽量还原|高度还原|像(?:原图|原作|参考|原文|原片|原视频|一点|一些)|'
     r'相似性|仿真度|还原感|神似|有点像|很像|更像|类似|仿得像|仿制|仿写|一模一样|不要太像|风格相近|相仿|相近|像素级还原|'
     r'(?:原图|原作|原文|原片|原视频|参考图|画风|文风|风格|运镜).{0,6}(?:差不多|一样|相近|接近|贴近|很像|有点像|相像|一致)|差不多(?:的)?(?:风格|画风|文风|感觉|效果)')
FIELDS='|'.join(sorted({k for group in FOCUS.values() for k in group}|{'整体','参考强度'},key=len,reverse=True))
CN='零一二三四五六七八九'
UNIT=r'(?:[-+]?\d+(?:\.\d+)?%|百分之(?:[零一二三四五六七八九十百]+|\d+)|(?:十|[零一二三四五六七八九\d]+)成[零一二三四五六七八九半]?)'
NUMBER=re.compile(UNIT)
ADVERB=r'(?:大概|大约|约|左右|差不多|是|为|在|有|达到|要|到|设为|设置为|控制在|希望|想要|保持|保留|需要|至少|最多|接近|程度|目标|[:=])*'
HINT=re.compile(CUE)
OTHER=re.compile(r'(?:占(?:比|据|画面)?|面积|亮度|透明度|缩放|裁掉|裁切|放大|缩小|浓度|饱和度|宽度|高度|位置|左上|右上|左下|右下|不透明度|进度|大小|留白|权重|降噪)'+ADVERB+'$')


def validate(value):
    if type(value) not in (int,float) or not 0<=value<=100:
        raise ValueError('目标相似度必须是 0 到 100 的数字')
    return int(value) if value==int(value) else value


def _cn(text):
    if text.isdigit():
        return int(text)
    if text=='一百':
        return 100
    if text in CN and len(text)==1:
        return CN.index(text)
    match=re.fullmatch(r'([一二三四五六七八九]?)十([一二三四五六七八九]?)',text)
    if not match:
        raise ValueError()
    return CN.index(match[1] or '一')*10+CN.index(match[2])


def _number(token):
    if token.startswith('百分之'):
        return validate(_cn(token[3:]))
    if '成' in token:
        tens,tail=token.split('成')
        return validate(_cn(tens)*10+(5 if tail=='半' else CN.index(tail)))
    return validate(float(token.rstrip('%')))


def parse(command):
    """Return (state, percent). Read only the instruction, never quoted samples or later prose."""
    first=re.split(r'[\r\n]',command[:1000],1)[0].strip()
    text=unicodedata.normalize('NFKC',first)
    text=re.split(r'(?:原文|引文|正文|素材|字幕|对话内容)[:：]',text,1)[0]
    text=re.sub(r'“[^”]*”|「[^」]*」|"[^"]*"|(?:https?://|@|[A-Za-z]:[\\/])[^\s,，;；]+',' ',text)
    if re.fullmatch(r'\d+(?:\s+\d+)+',text):
        return 'none',None
    text=re.sub(r'\s+','',text).replace('−','-')
    if not text or re.search(r'(?:不用|无需|不需要|不要求|不必|不设|不指定|不要)(?:设置|指定|考虑|追求)?(?:相似度|模仿|还原度)|(?:相似度|模仿程度)(?:不限|随意|不限制|无所谓)',text):
        return 'none',None
    if re.search(r'(?:测量|评估|判断|计算|测一下|比较|看看|分析|检测|对比)[^,。;]{0,24}(?:相似度|有多像)|相似度(?:是|有)?多少',text):
        if not NUMBER.search(text) or not re.search(r'要求|目标|希望|想要|模仿|设为|控制在',text):
            return 'measure',None
    if re.fullmatch(r'(?:大概|大约|约)?\d+%?[~至到–-]\d+%',text):
        return 'multiple',None
    if re.fullmatch(r'[一二三四五六七八九]{2}成(?:像|左右)?',text):
        return 'multiple',None
    if re.fullmatch(r'\d{1,3}(?:[.]\d+)?',text):
        try:
            return 'target',validate(float(text))
        except ValueError:
            return 'invalid',None
    # Bare turns such as "#图片# 90%" can resume a clarification in the current chat.
    values=set()
    asking=False
    ranged=False
    for part in re.split(r'[，,。；;！？!?]',text):
        cues=bool(HINT.search(part) or re.search(r'(?:还原|接近|像原来|参考原图)'+ADVERB+r'\d+%',part))
        asking|=cues
        for m in NUMBER.finditer(part):
            left,right=part[:m.start()],part[m.end():]
            if OTHER.search(left) or re.match(r'(?:的)?(?:画幅|面积|透明度|亮度|不透明度|画面|篇幅|时长|占比|大小|宽度|高度)',right):
                continue
            if not (cues or re.search('(?:'+FIELDS+')'+ADVERB+'$',left)
                    or re.match(r'(?:左右|上下)?(?:像|相似|还原|接近|模仿)',right)
                    or re.fullmatch(ADVERB,left) and re.fullmatch(r'(?:左右|上下|吧|就好|即可|就行)*',right)
                    or re.search(r'(?:像|仿|原图|原文|原片|原视频)(?:的|大概|大约|约)?$',left)
                    or '成' in m[0] and left.endswith('保留')):
                continue
            if re.fullmatch(r'[一二三四五六七八九]{2}成',m[0]):
                return 'multiple',None
            try:
                values.add(_number(m[0]))
                ranged|=bool(re.search(r"\d%?[~至到–-]\d+%",part))
            except (ValueError,OverflowError):
                return 'invalid',None
        if cues and not NUMBER.search(part):
            plain=re.search('(?:'+CUE+')'+ADVERB+r'([-+]?\d{1,4})(?:左右|上下|吧|就好|即可|就行)?$',part)
            if plain:
                try:
                    values.add(validate(int(plain[1])))
                except ValueError:
                    return 'invalid',None
    if len(values)>1 or ranged:
        return 'multiple',None
    if values:
        return 'target',values.pop()
    return ('ask' if asking else 'none'),None


def question(tag,kind,state):
    name=NOUN[kind]
    reason={'ask':'','invalid':'相似度需要在 0% 到 100% 之间。','multiple':'这次有多个比例，请先确定一个总体目标。'}[state]
    return (f'提示词蒸馏器·{tag}。本轮只向用户追问，不读取素材、不保存、不调用外审。'
            f'请问「{reason}你希望与{name}的相似度是多少？例如 90% 尽量贴近，70% 保留主要特征，40% 只借鉴部分特点。也可以给其他比例。」'
            f'用户可以回复「#{tag}# 90%」。在同一对话仅回复比例时，沿用刚才的素材、要求与类别，将该比例接在 #{tag}# 后重新调用 hook，再继续；不要跨任务沿用。')


def check(record,kind):
    if 'similarity' not in record:
        if 'similarity_focus' in record:
            raise ValueError('指定相似范围时需要目标相似度')
        return None
    n=validate(record['similarity'])
    focus=record.get('similarity_focus','')
    category='text' if kind=='novel' else kind
    if not isinstance(focus,str) or (focus and focus not in FOCUS[category]):
        raise ValueError('无效相似范围，可用 '+'、'.join(FOCUS[category]))
    if category=='image' and record.get('scope') in ('style','character'):
        required='画风' if record['scope']=='style' else '角色'
        if not focus:
            focus=required
        if focus not in (('画风','配色','光影') if required=='画风' else ('角色',)):
            raise ValueError('相似范围与提取范围冲突')
    return n,focus


def policy(n):
    """The host uses these priorities to choose details before it writes either language."""
    if n==0:
        return '不主动模仿，按本次明确要求独立创作。','Create independently, following only the explicit requirements.'
    if n<40:
        return '只借鉴整体气质，具体表现重新设计。','Borrow only the broad mood and develop a fresh treatment.'
    if n<70:
        return '选取少量标志性特征，其余细节自由变化。','Retain a few distinctive traits and vary the remaining details.'
    if n<90:
        return '保留主要特征和相对关系，次要细节可变化。','Keep the main traits and their relationships, varying secondary details.'
    if n<100:
        return '尽量贴近主要特征和可辨细节，只做小幅变化。','Closely follow the main traits and distinguishing details, allowing minor variation.'
    return '尽可能保留有依据的细节，不自行添加新特征。','Retain all supported details and avoid adding new traits.'


def target(record,kind):
    match=check(record,kind)
    if not match:
        return None
    n,focus=match
    category='text' if kind=='novel' else kind
    zh,en=policy(n)
    subject=FOCUS[category].get(focus,'requested features')
    return dict(percent=n,focus=focus,
                zh=f'{focus or "指定范围"}目标相似度 {n}%。{zh}',
                en=f'Aim for {n}% similarity in {subject}. {en}')


def guidance(kind,state,value):
    if state=='measure':
        return '用户询问实测相似度。不要把它当作生成目标，按对照素材说明依据和差异，缺乏可靠度量时不要编造百分数。'
    if state!='target':
        return ('只按同一任务已确认的相似度继续，勿跨任务套用。若用户明确要求模仿或相似但程度含糊且尚未给数值，'
                '先问希望多少相似度，确认前不提取、不复审、不保存。普通提取、构图占比和局部取样无需追问。')
    category='text' if kind=='novel' else kind
    priorities={
        'text':'按强度取舍叙事视角、句式节奏、称呼和用词。台词用原创短例，人物事实、关系和知识边界不可随比例改变。',
        'image':'按强度取舍轮廓、色阶、材质、边缘和构图，纯画风不复制角色；只要求局部相似时只约束该部分。',
        'video':'按强度取舍动作节拍、运镜轨迹、构图与转场，保持证据中的时间码、实际动作与连续性。'
    }[category]
    return (f'本次目标相似度 {value}%，无需再问。{policy(value)[0]}{priorities}'
            '明确要求替换的内容优先，低强度也不篡改事实。把取舍落实到双语用词，不能只写比例。'
            f'草稿 JSON 必填数字 "similarity":{value}。如仅限定某一维度，另填 similarity_focus（{"、".join(FOCUS[category])} 之一），其余省略。'
            '用户仅补充比例时沿用同一对话刚才待确认的素材与要求。报告保留和允许变化的特征。禁止声称实测达到该比例或换算成 LoRA 权重、降噪值。')
