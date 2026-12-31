"""Multiple reference images and format-independent prompt utilities."""
import math
import re
import statistics

STRATEGIES={'auto':'按本次要求','separate':'逐张独立提取','common':'只取共同画风','mix':'分图指定角色和画风'}

def gallery(paths,palette,region=None):
    import visual
    if not 2<=len(paths)<=8:
        raise ValueError('多图对照每组需要 2–8 张图片')
    rows=[]
    for i,path in enumerate(paths,1):
        metrics=visual.profile(path,palette,region)
        rows.append(dict(index=i,**metrics))
    keys=('luma','contrast','saturation_pct','bright_pct','dark_pct','fine_contrast')
    stats={}
    for key in keys:
        values=[r['tone'][key] for r in rows if key in r['tone']]
        if len(values)==len(rows):
            stats[key]={'min':min(values),'median':round(statistics.median(values),2),'max':max(values)}
    result={'references':rows,'summary':stats}
    if palette:
        def rgb(value):
            return bytes.fromhex(value[1:])
        def near(a,b):
            return math.dist(rgb(a),rgb(b))<=38
        # One vote per reference. Never average unrelated colours.
        shared=[]
        for row in rows:
            for color,pct in zip(row['palette'],row['palette_pct']):
                if pct<3 or any(near(color,c['swatch']) for c in shared):
                    continue
                if all(any(near(color,c) and p>=3 for c,p in zip(r['palette'],r['palette_pct'])) for r in rows):
                    shared.append({'swatch':color})
        result['common_swatches']=[c['swatch'] for c in shared]
    return result

def checks(data):
    """Collect actionable local warnings without auto-deleting intentional contrasts."""
    warnings=[]
    if data.get('scope') in ('style','character'):
        return warnings
    from visual import TOKEN
    content=' '.join(v for v in (data.get('style'),data.get('resolved_positive',data.get('en')),
                                  data.get('composition')) if isinstance(v,str))
    variables=data.get('variables') or {}
    if not isinstance(variables,dict):
        raise ValueError('variables 必须为对象')
    for key in dict.fromkeys(TOKEN.findall(content)):
        if not variables.get(key):
            warnings.append('待填写变量 '+key)
    def phrases(value):
        return {x.strip().casefold() for x in re.split('[,.，;；\n]',value) if len(x.strip())>=3}
    negative=data.get('negative')
    if isinstance(negative,str):
        for word in sorted(phrases(content)&phrases(negative))[:5]:
            warnings.append('正负提示中同时出现 '+word[:60])
    return warnings

def render(data,values,variant=None):
    """Produce an English prompt without mutating an archived card."""
    from visual import TOKEN
    import precision
    if data.get('kind') not in ('image','video') or not isinstance(values,dict):
        raise ValueError('仅支持图片或视频 prompt.json 与 JSON 变量对象')
    if variant and (data.get('kind')!='image' or not data.get('scope')):
        raise ValueError('只支持 Anima 画风卡')
    en=data['en']
    if data['kind']=='image' and data.get('scope'):
        en=precision.compile_prompt(data,variant)
    allowed=set(TOKEN.findall(en))
    if not set(values)<=allowed:
        raise ValueError('模板没有变量 '+', '.join(sorted(set(values)-allowed)))
    defaults=dict(data.get('variables') or {})
    defaults.update(values)
    missing=[k for k in sorted(allowed) if not isinstance(defaults.get(k),str) or not defaults[k].strip()]
    if missing:
        raise ValueError('请补全变量 '+', '.join(missing))
    text=TOKEN.sub(lambda m:defaults[m[1]].strip(),en)
    if '{{' in text or '}}' in text:
        raise ValueError('存在未解析的变量')
    return {'positive':text,'negative':data.get('negative',''),'editable':sorted(allowed)}
