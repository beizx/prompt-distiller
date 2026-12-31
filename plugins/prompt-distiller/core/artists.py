"""Anima artist hints. The index describes visual traits, never authorship."""
import re
import unicodedata

MODES={'auto':'自动匹配并融合','description':'仅画风描述','tag':'仅画师标签','hybrid':'标签与画风融合'}
ROLES=('整体','线条','上色','光影','氛围','背景')
# Short, inspectable heuristics. Synonyms count once per trait.
TRAITS={
    '细线':'细线|纤细|细密线|精细线|fine line|thin line|fine ink|delicate line',
    '繁复':'繁复|密集|细密|精雕|精细装饰|intricate|ornate|filigree',
    '虹彩':'虹彩|棱镜|五彩折光|七彩|prismatic|iridescen|rainbow',
    '花卉':'花卉|花瓣|花海|花丛|繁花|花朵|floral|flowers|petals',
    '梦幻':'幻想|梦幻|童话|奇幻|fantasy|dreamlike|fairytale',
    '透光':'通透|透光|透明|晶莹|translucen|luminous|transparent',
    '逆光':'逆光|背光|轮廓光|backlit|backlight|rim light',
    '淡彩':'粉彩|淡彩|低饱和|浅粉|pastel|muted colors',
    '水彩':'水彩|水粉|晕染|watercolor|watercolour|gouache',
    '纸感':'纸感|纸纹|纸张|纸质|paper grain|paper texture',
    '厚涂':'厚涂|油画|笔触堆叠|painterly|impasto|oil paint',
    '块面':'块面|色块|平涂|flat colo|cel shad|color blocks',
    '霓虹':'霓虹|荧光色|neon|fluorescent',
    '鲜色':'高饱和|鲜艳|撞色|vibrant|saturated colors',
    '几何':'几何|图形化|几何形|graphic shape|geometric',
    '强反差':'强反差|高对比|明暗对照|high contrast|chiaroscuro',
    '柔光':'柔光|薄雾|朦胧|柔和光|hazy|soft light|diffused light',
    '电影感':'电影感|电影光|cinematic|film still',
    '留白':'留白|极简|负空间|negative space|minimalist',
    '远景':'远景|全景|远眺|广角|大场景|panoram|wide shot|vista',
    '云天':'云层|云海|积云|云霞|天空|clouds|skyscape',
    '建筑':'建筑|街道|都市|城市|城堡|楼宇|architecture|cityscape|castle',
    '暗调':'暗调|深色调|低调光|暗色|low.key|dark tones',
    '金属':'金属|机械|机甲|metallic|mechanical|mecha',
    '颗粒':'颗粒|粗糙|砂砾|grainy|gritty',
    '墨线':'墨线|墨迹|水墨|ink wash|ink lines|ink drawing',
}
PROFILES={
    'fuzichoco':'虹彩 繁复 透光 花卉 梦幻 细线',
    'mocha (cotton)':'远景 云天 逆光 柔光 建筑 梦幻',
    'nardack':'花卉 柔光 细线 梦幻 淡彩',
    'teffish':'水彩 花卉 淡彩 透光 细线',
    'loundraw':'电影感 留白 逆光 云天 淡彩',
    'tokyogenso':'建筑 远景 繁复 云天 颗粒',
    'banishment':'远景 建筑 逆光 电影感 暗调',
    'yuumei':'霓虹 透光 鲜色 梦幻 建筑',
    'mika pikazo':'几何 鲜色 块面 霓虹 繁复',
    'yoneyama mai':'几何 细线 鲜色 留白 块面',
    'redjuice':'金属 几何 细线 强反差',
    'wlop':'厚涂 逆光 金属 电影感 强反差',
    'guweiz':'厚涂 暗调 电影感 霓虹 柔光',
    'lack':'厚涂 金属 暗调 强反差 繁复',
    'heikala':'纸感 水彩 墨线 淡彩 留白',
    'toi8':'纸感 墨线 颗粒 淡彩 建筑',
    'tsukushi akihito':'颗粒 水彩 繁复 梦幻 纸感',
    'kantoku':'细线 块面 逆光 透光',
    'hiten (hitenkei)':'柔光 细线 淡彩 逆光 透光',
    'shigure ui':'淡彩 细线 块面 水彩',
}

def rank(text):
    hit={k for k,v in TRAITS.items() if re.search(v,text[:6000],re.I)}
    results=[]
    for name,features in PROFILES.items():
        matches=[k for k in features.split() if k in hit]
        if len(matches)>=2:
            results.append(dict(tag='@'+name,traits=matches))
    return sorted(results,key=lambda m:-len(m['traits']))[:3]


def tags(value):
    if isinstance(value,str):
        value=[s.strip() for s in re.split('[,，、]',value) if s.strip()]
    if not isinstance(value,list) or len(value)>3:
        raise ValueError('每次最多融合 3 位画师')
    result=[]
    for item in value:
        if isinstance(item,str):
            item={'tag':item}
        if not isinstance(item,dict) or set(item)-{'tag','role'}:
            raise ValueError('画师需要 tag 和可选的 role')
        name=item.get('tag')
        role=item.get('role','整体')
        if not isinstance(name,str) or role not in ROLES or any(ord(c)<32 for c in name):
            raise ValueError('画师名或负责的特征无效')
        name=unicodedata.normalize('NFKC',name).strip().removeprefix('@').replace('_',' ')
        name=re.sub(' +',' ',name).strip()
        if not re.fullmatch(r"[\w][\w .'+-]*(?:\s?\([\w .'+-]+\))?",name) or len(name)>64 or re.search(
                r'(?i)\.(png|gif|webp|jpe?g|avif|bmp|json|safetensors|txt|mp4)$',name):
            raise ValueError('画师需要纯标签名，不能填写文件、链接或权重表达式')
        tag='@'+name
        if tag.casefold() in [x['tag'].casefold() for x in result]:
            raise ValueError('画师标签重复')
        result.append(dict(tag=tag,role=role))
    return result


def requested(command,s):
    """Resolve explicit model and comparison requests in this instruction only."""
    first=re.split(r'[\r\n]',command[:1000],1)[0]
    first=re.sub(r'(?:原文|引文|正文|素材|字幕)[:：].*|“[^”]*”|"[^"]*"|(?:https?://|[A-Za-z]:[\\/])\S+|@\S+\.(?:png|webp|jpe?g|gif|avif|bmp)\b',' ',first,flags=re.I)
    # A named alternative takes precedence even when the saved model is Anima.
    other=re.search(r'(?<![a-z])(moss|sdxl|krea\s*2)(?![a-z])',first,re.I)
    if other:
        return dict(s,target_model=re.sub(r'\s+','',other[1].lower()))
    named=re.search(r'(?<![a-z])anima(?![a-z])',first,re.I)
    explicit=re.search(r'画师(?:标签|匹配|融合|串)|@画师|(?:^|\s|用|按|参考|选|加|合|[，,])@[A-Za-z][\w-]*(?=[，,。 \t]|$)',first)
    if not named and s.get('target_model')!='anima' and (not explicit or re.search('(?:不用|不加|不要|无需)(?:使用)?@?画师',first)):
        return s
    selected=dict(s,target_model='anima')
    for key,pattern in [('description',r'(?:仅用?|只用?)画风描述|(?:不用|不加|不要|无需)(?:使用)?@?画师'),
                        ('tag',r'(?:仅用?|只用?)@?画师(?:标签|串)?'),
                        ('hybrid',r'融合|结合|混合')]:
        if re.search(pattern,first):
            selected['artist_mode']=key
            break
    return selected


def prepare(data,s):
    data.pop('artist_match',None)
    data.pop('prompt_variants',None)
    if data['target_model']!='anima' or data['scope']=='character':
        data.pop('artist_tags',None)
        data.pop('artist_mode',None)
        return data
    mode=data.get('artist_mode',s.get('artist_mode','auto'))
    if not isinstance(mode,str) or mode not in MODES:
        raise ValueError('无效画师模式')
    selected=tags(data.get('artist_tags',s.get('artist_names','')))
    for key in ('style','style_zh','en','composition'):
        if not isinstance(data.get(key,''),str):
            raise ValueError(key+' 需为字符串')
    style=' '.join(data.get(k,'') for k in ('style_zh','style'))
    for k in ('style','en','composition'):
        if re.search(r'(?<!\w)@[\w]',str(data.get(k,''))):
            raise ValueError('请将画师标签单独写入 artist_tags，保持三套提示词相互独立')
    options=rank(style)
    n=data.get('similarity')
    if n is not None:
        from similarity import validate
        n=validate(n)
    reason=''
    chosen=selected
    source='指定' if chosen else '风格候选'
    if n==0 or (mode=='auto' and n is not None and n<40):
        reason='低相似度优先仅用描述，按目标取舍画风。'
        chosen=[]
    elif not chosen and options:
        chosen=[dict(tag=options[0]['tag'],role='整体')]
    elif not chosen:
        reason='库中缺少至少两个吻合特征，已保留画风描述。可手动指定画师。'
    if chosen and (not data.get('style','').strip() or not data.get('style_zh','').strip()):
        raise ValueError('生成三组提示词需单独填写 style 和 style_zh')
    active=('hybrid' if mode=='auto' else mode) if chosen else 'description'
    if mode=='description' and not chosen:
        reason='仅使用画风文字。'
    data.update(artist_tags=selected,artist_mode=mode,
                artist_match=dict(mode=active,selected=chosen,candidates=options,source=source if chosen else '无',note=reason))
    return data


def variants(data):
    """Keep the entire scene identical across three text-to-image conditions."""
    scene=[] if data['scope']=='style' else [data['en']]
    if data['scope']=='match':
        scene.append(data.get('composition',''))
    style=data.get('style','')
    def join(*parts):
        items=list(dict.fromkeys(x.strip() for x in parts if x and x.strip()))
        return ' '.join(x if x.endswith(('.','!','?')) else x+'.' for x in items)
    out={'description':join(*scene,style)}
    chosen=tags(data['artist_match']['selected'])
    if chosen:
        # Comfy interprets raw parentheses as emphasis even inside artist names.
        names=', '.join(a['tag'].replace('(',r'\(').replace(')',r'\)') for a in chosen)
        out.update(tag=join(names,*scene),hybrid=join(names,*scene,style))
    return out


def summary(data):
    a=data['artist_match']
    names='、'.join(x['tag']+'（'+x['role']+'）' for x in a['selected'])
    return MODES[a['mode']]+' · '+(names or '无画师标签')+('。'+a['note'] if a['note'] else '')


def export(data):
    a=data['artist_match']
    lines=['Anima · '+summary(data),'标签代表风格参考，不判断原作者。多位画师共享条件，特征分工由文字描述补充。']
    for m in a['candidates']:
        lines.append(m['tag']+'  ·  '+' / '.join(m['traits']))
    for key,prompt in data['prompt_variants'].items():
        lines.extend(['',MODES[key],prompt])
    lines.extend(['','共用负向词',data.get('negative','') or '（空）','',
                  '先替换双花括号变量。对照时固定种子、尺寸、采样器、步数和 CFG。'])
    return '\n'.join(lines)+'\n'


def feedback(comparison):
    """Only flag the largest tone deviations. No invented style score."""
    prompts=[]
    for field,limit,up,down in [
        ('luma',10,'softer overall exposure','brighter overall exposure'),
        ('saturation_pct',7,'a more restrained palette','richer color saturation'),
        ('contrast',8,'gentler tonal transitions','stronger value separation'),
        ('fine_contrast',1.5,'softer edges and finer grain','more visible fine linework')]:
        d=comparison['delta'].get(field,0)
        if abs(d)>=limit:
            prompts.append((abs(d)/limit,up if d>0 else down))
    return [p for _,p in sorted(prompts,reverse=True)[:2]]
