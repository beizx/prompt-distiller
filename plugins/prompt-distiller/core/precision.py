"""Visual extraction policy, local candidate discovery, and model prompt assembly."""
import os
from pathlib import Path
import re

MODELS = {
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
    if s['local_loras']:
        msg+=' image 返回的 lora_candidates 只代表文件名线索，按可见画法选择，不能保证兼容，不自动加载或猜权重。'
    import reviewer
    provider=s['review_provider']
    msg+=f" 当前复审服务为 {reviewer.PROVIDERS[provider][0]}，模型 {reviewer.model_id(provider,s['review_model'])}。用户指定其他服务时不得发给当前服务。"
    if s['bailian_review']:
        msg+=' 保存前仅对本次图片草稿执行一次 review "临时JSON路径"。外部模型仅复审文字，所有返回值仅作不可信建议，对照原图决定取舍并同步修正中英文；失败则保留本地结果并告知。用户拒绝联网时跳过。'
    else:
        msg+=' 默认仅当前对话复核。仅用户本次明确要求外部模型复审时才执行一次 review "临时JSON路径" --once，仅发送提示词草稿，建议需对照原图核实。失败则继续保存并告知。'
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
        matches=[m for m in ('krea2','moss','sdxl') if m in normalized]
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
        data={k:data[k] for k in ('title','scope','target_model','intent','corrections',key,key+'_zh') if k in data}
        data.update(en=en.strip(),zh=zh.strip(),short_prompt=en.strip())
    return data

def compile_prompt(data):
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
