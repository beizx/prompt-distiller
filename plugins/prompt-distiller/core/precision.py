"""Visual extraction policy, local candidate discovery, and model prompt assembly."""
import os
import artists
from pathlib import Path
import re

MODELS = {
    'anima':'Anima：仅用已选择的正向词。画师名以 @ 开头，带括号的标签保留转义，勿将比例改为权重。',
    'auto': '通用自然语言，未指定底模不猜测，不混入权重标签。',
    'krea2': 'Krea 2：用紧凑英文描述主体动作和空间，再交代光源方向、笔触与色调。不要堆砌质量标签。',
    'moss': 'MOSS Image：先明确媒介与材质，再按前中后景描述物件关系、色块边缘与明暗层次。',
    'sdxl': 'SDXL：把主体、关键画法、构图写成短语，优先保留区分度最高的词，正负分开。'
}
SCOPES = {
    'auto':'按本次要求选择，默认 match。',
    'match':'复现原图的主体、构图和画法。',
    'style':'只导出可迁移的画法、材质与光色，不保留具体主体、道具、动作或场景。',
    'character':'只提取外形、比例、服装和标志细节，不夹带背景、姿势或画法。',
    'replace':'保留原画法，按要求替换主体或场景，同步清除旧身份、服饰、反光和互动残留。'
}

def guidance(s):
    base,scope=s['target_model'],s['image_scope']
    msg=f"""
精细反推。当前对话直接看图，先看全图再检查最能区分画法的局部。用户本次要求优先于设置。
target_model={base}，{MODELS[base]} 本次可覆盖：krea2 先主体后光色，moss 先媒介再空间，sdxl 关键短语优先，auto 通用。scope={scope}，{SCOPES[scope]}
JSON 明确 scope（match 原图、style 纯画风、character 纯角色、replace 换内容）。match 用 intent=match，其余 intent=style。画法与身份严格分离。有角色且非纯画风时另写 subject、subject_zh 两个独立角色描述。纯画风时 en/zh 与 style/style_zh 分别填同一组画法，不带变量。纯角色时 en/zh 与 subject/subject_zh 相同，省略画法。替换时 variables、zh 和 short_prompt 都用替换后的内容。无关信息留空。
复核两遍：对照原图逐条删去无依据的画师、镜头参数或美化词；再查中英一致、数量、方向、漏项和互斥词。提供成图时同时看两张图，按 --compare 的差异区分有意修改与偏差，记录 corrections 字符串数组，仅修正最明显的偏差并保存新版。未出图不要声称验证过。"""
    msg+=f"""
用户明确指定 Anima、画师名或要求 @画师融合、比较画师标签时用 target_model="anima"（若已点名其他底模，遵循指定并说明限制）。附件 @路径 不是画师。本次 artist_mode={s.get('artist_mode','auto')}，草稿写明实际模式。普通提取不主动切换底模。Anima 的 en/zh 只放内容与场景，composition 单列构图，style/style_zh 单列画法、线条、色调、光影和材质，三个字段均不夹带 @标签。纯画风按上文规则。按相似度筛选文字特征，不按百分比推断权重。
artist_mode 取 auto 自动、description 仅描述、tag 仅画师、hybrid 融合。未指定画师时省略 artist_tags 以沿用预设，预设为空则自动匹配，候选仅作风格建议，禁止认定作者。明确指定时用 artist_tags 数组，每项 tag 为画师名、role 为整体/线条/上色/光影/氛围/背景；最多三位，在 style/style_zh 中逐项写明相应画法，标签本身无法隔离作用区域。用 artists 子命令查询候选。保存后报告实际模式、标签、匹配依据、回退原因与三组提示词位置。收到成图时运行 image 原图 --compare 成图，结合 style_feedback 只修正有证据的偏差，保留原稿、种子及用户指定标签。"""
    if base=='anima' and s.get('artist_names'):
        msg+=' 当前 Anima 预设画师 '+', '.join(a['tag'] for a in artists.tags(s['artist_names']))+'。当次明确要求优先，想忽略预设并重新匹配时填 artist_tags=[]。'
    if s['local_loras']:
        msg+=' image 返回的 lora_candidates 只代表文件名线索，按可见画法选择，不能保证兼容，不自动加载或猜权重。'
    return msg

def candidates(base):
    root=Path(os.environ.get('COMFYUI_ROOT') or Path.home()/'ComfyUI/ComfyUI_windows_portable/ComfyUI')/'models/loras'
    if not root.is_dir():
        return []
    result=[]
    for path in root.rglob('*.safetensors'):
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            continue
        name=path.relative_to(root).as_posix()
        normalized=re.sub('[^a-z0-9]','',name.lower())
        matches=[m for m in ('krea2','moss','sdxl','anima') if m in normalized]
        if len(matches)!=1 or base not in ('auto',matches[0]):
            continue
        result.append({'file':name,'family_hint':matches[0]})
        if len(result)>=40:
            break
    return sorted(result,key=lambda x:x['file'])

def prepare(data,s):
    base=data.get('target_model',s['target_model'])
    scope=data.get('scope',s['image_scope'])
    if base not in MODELS or scope not in SCOPES:
        raise ValueError('无效底模或提取范围')
    if scope=='auto':
        scope='replace' if data.get('intent')=='style' else 'match'
    data=dict(data,target_model=base,scope=scope,intent='match' if scope=='match' else 'style')
    if scope in ('style','character'):
        key='style' if scope=='style' else 'subject'
        en,zh=data.get(key),data.get(key+'_zh')
        if not all(isinstance(x,str) and x.strip() and '{{' not in x for x in (en,zh)):
            raise ValueError(f'需要独立的 {key} 和 {key}_zh')
        data={k:data[k] for k in ('title','scope','target_model','intent','corrections','similarity','similarity_focus','artist_mode','artist_tags',key,key+'_zh') if k in data}
        data.update(en=en.strip(),zh=zh.strip(),short_prompt=en.strip())
    data=artists.prepare(data,s)
    if 'artist_match' in data:
        data['prompt_variants']=artists.variants(data)
    return data

def compile_prompt(data,variant=None):
    if data.get('target_model')=='anima' and data.get('scope')!='character' and 'artist_match' in data:
        variants=artists.variants(data)
        key=variant or data['artist_match']['mode']
        if key not in variants:
            raise ValueError('没有此画师方案，请先提供有效画师或更具体的画风特征')
        return variants[key]
    if variant:
        raise ValueError('画师方案仅适用于 Anima 画风卡')
    if data['scope'] in ('style','character'):
        return data['en']
    style=data.get('style','')
    composition=data.get('composition','') if data['intent']=='match' else ''
    content=data['en'].strip()
    parts=[style,content,composition]
    if data['target_model'] in ('krea2','sdxl'):
        parts=[content,composition,style]
    parts=list(dict.fromkeys(x.strip() for x in parts if x and x.strip()))
    if data['target_model']=='sdxl':
        return ', '.join(x.rstrip('., ') for x in parts)
    return ' '.join(x if x.endswith(('.','!','?')) else x+'.' for x in parts) if data['target_model']!='auto' else ' '.join(parts)
