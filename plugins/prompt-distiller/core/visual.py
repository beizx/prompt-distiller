"""Local reference measurements and guidance for image prompt cards."""
import math
import re

ZONES=('左上','上中','右上','左中','中央','右中','左下','下中','右下')
TOKEN=re.compile(r'\{\{\s*([\w.-]+)\s*\}\}')


def measure(im,palette=True,region=None):
    from PIL import ImageStat,ImageOps
    # Align orientation with what viewers show. Bound work on very large sources.
    src=ImageOps.exif_transpose(im)
    if region is not None:
        x,y,u,v=region
        if not (0<=x<u<=100 and 0<=y<v<=100):
            raise ValueError('局部范围按左、上、右、下百分比填写，范围 0–100')
        w,h=src.size
        src=src.crop((int(w*x/100),int(h*y/100),math.ceil(w*u/100),math.ceil(h*v/100)))
    size=list(src.size)
    visible=None
    if 'A' in src.getbands() or 'transparency' in src.info:
        src=src.convert('RGBA')
        src.thumbnail((2048,2048))
        visible=src.getchannel('A').point(lambda a:255 if a>=16 else 0)
        if not visible.getbbox():
            raise ValueError('图片或所选区域完全透明')
    rgb=src.convert('RGB')
    rgb.thumbnail((2048,2048))
    gray=rgb.convert('L')
    hist=gray.histogram(visible)
    stats=ImageStat.Stat(gray,visible)
    count=sum(hist)
    tone={'luma':round(stats.mean[0],1),'contrast':round(stats.stddev[0],1),
          'bright_pct':round(100*sum(hist[210:])/count,1),
          'dark_pct':round(100*sum(hist[:90])/count,1)}
    # Standardize scale before comparing local intensity transitions.
    from PIL import ImageFilter, ImageChops
    sample=gray.copy()
    sample.thumbnail((768,768))
    if min(sample.size)>=16:
        diff=ImageChops.difference(sample,sample.filter(ImageFilter.GaussianBlur(1.2)))
        mask=None
        if visible is not None:
            mask=visible.resize(sample.size).filter(ImageFilter.MinFilter(5))
        if mask is None or mask.getbbox():
            tone['fine_contrast']=round(ImageStat.Stat(diff,mask).mean[0],2)
    zones=[]
    w,h=gray.size
    for y in range(3):
        for x in range(3):
            x0,y0=w*x//3,h*y//3
            box=(x0,y0,max(x0+1,w*(x+1)//3),max(y0+1,h*(y+1)//3))
            mask=visible.crop(box) if visible is not None else None
            zones.append(None if mask is not None and not mask.getbbox()
                         else round(ImageStat.Stat(gray.crop(box),mask).mean[0]))
    tone['luma_grid']=zones
    result={'size':size,'format':im.format,'tone':tone}
    if region is not None:
        result['region_pct']=list(region)
    if visible is not None:
        result['visible_pct']=round(100*count/(w*h),2)
    if palette:
        # Measure color bias separately from value. Similar saturation can hide a hue shift.
        bands={}
        for key,start,end in [('shadows',0,90),('midtones',90,210),('lights',210,256)]:
            mask=gray.point([255 if start<=i<end else 0 for i in range(256)])
            if visible is not None:
                mask=ImageChops.multiply(mask,visible)
            if mask.histogram()[255]>=count*.01:
                bands[key]=[round(v) for v in ImageStat.Stat(rgb,mask).mean]
        result['band_rgb']=bands
        sat=rgb.convert('HSV').getchannel('S')
        tone['saturation_pct']=round(ImageStat.Stat(sat,visible).mean[0]/2.55,1)
        # Compute shares from indexed pixels, in descending order.
        if visible is not None:
            from PIL import Image
            # Pack only visible pixels; do not turn cut-out backgrounds into black swatches.
            import itertools
            stride=math.ceil(count/65536)
            indices=itertools.islice(itertools.compress(range(w*h),visible.tobytes()),0,None,stride)
            src_pixels=rgb.load()
            pixels=[src_pixels[i%w,i//w] for i in indices]
            rgb=Image.new('RGB',(len(pixels),1))
            rgb.putdata(pixels)
        else:
            rgb.thumbnail((256,256))
        q=rgb.quantize(colors=5)
        colors=q.getpalette()
        parts=sorted(q.getcolors(),reverse=True)
        result['palette']=['#%02x%02x%02x'%tuple(colors[i*3:i*3+3]) for _,i in parts]
        result['palette_pct']=[round(n*100/(q.width*q.height),1) for n,_ in parts]
    return result


def profile(path,palette=True,region=None):
    from PIL import Image
    with Image.open(path) as im:
        return measure(im,palette,region)


def compare(reference,generated):
    a,b=reference['tone'],generated['tone']
    delta={k:round(b[k]-v,1) for k,v in a.items() if k!='luma_grid' and k in b}
    grid=[None if x is None or y is None else y-x for x,y in zip(a['luma_grid'],b['luma_grid'])]
    changes=[]
    for key,threshold,up,down in (
        ('luma',10,'降低整体亮度','提高整体亮度'),
        ('dark_pct',6,'减小深色块面积，抬高暗部','补回深色块'),
        ('bright_pct',6,'减少大面积高光','恢复亮部面积'),
        ('saturation_pct',7,'降低饱和度','增加饱和度'),
        ('contrast',8,'柔化明暗反差','增加明暗层次')):
        diff=delta.get(key,0)
        if abs(diff)>=threshold:
            changes.append(up if diff>0 else down)
    ar=lambda data:data['size'][0]/data['size'][1]
    if abs(ar(generated)/ar(reference)-1)>.02:
        changes.append('先统一宽高比再核对构图')
    elif grid:
        # Subtract global exposure drift before flagging a local discrepancy.
        local=[0 if v is None else v-delta.get('luma',0) for v in grid]
        i=max(range(len(local)),key=lambda j:abs(local[j]))
        if abs(local[i])>=24:
            changes.append(ZONES[i]+('相对过亮' if local[i]>0 else '相对过暗')+'，检查光源位置与遮挡')
    if abs(delta.get('fine_contrast',0))>=1.5:
        changes.append('检查细线、锐化与颗粒是否过强' if delta['fine_contrast']>0 else '检查细线与纹理是否丢失')
    colors={}
    for key,label in [('shadows','暗部'),('midtones','中间调'),('lights','亮部')]:
        src=reference.get('band_rgb',{}).get(key)
        dst=generated.get('band_rgb',{}).get(key)
        if not src or not dst:
            continue
        colors[key]={'reference':src,'generated':dst}
        diff=[y-x for x,y in zip(src,dst)]
        if max(diff)-min(diff)>=14:
            names='红绿蓝'
            changes.append(label+'相对偏'+names[diff.index(max(diff))]+'，核对'+names[diff.index(min(diff))]+'色分量')
    return {'reference':a,'generated':b,'delta':delta,'band_rgb':colors,
            'sizes':[reference['size'],generated['size']],
            'zone_luma_delta':dict(zip(ZONES,grid)),'adjustments':changes}


def tone_words(tone):
    words=[]
    if tone['luma']>=175 and tone['bright_pct']>=25:
        words.append('high-key lighting with broad luminous areas')
    elif tone['luma']<=90 and tone['dark_pct']>=45:
        words.append('low-key lighting with large areas of deep shadow')
    if tone['dark_pct']<5:
        words.append('lifted shadows with very few dark patches')
    if 'saturation_pct' in tone:
        sat=tone['saturation_pct']
        if sat<1:
            words.append('monochrome')
        elif sat<27:
            words.append('muted low-saturation colors')
        elif sat>60:
            words.append('vivid saturated colors')
    return ', '.join(words)


def direct(data,zh=False):
    """Compile the chat prompt independently from the reusable diffusion template."""
    suffix='_zh' if zh else ''
    def field(k):
        return data.get(k+suffix,'')
    style,avoid=field('style'),field('negative')
    if not style:
        raise ValueError('请同时填写 style 和 style_zh')
    content=data['zh'].strip() if zh else data['resolved_positive']
    parts=[]
    observed=data.get('observed')
    size=observed.get('size') if isinstance(observed,dict) else None
    if (data['intent']=='match' and isinstance(size,(list,tuple)) and len(size)==2
            and all(type(v) is int and v>0 for v in size)):
        w,h=size
        parts.append(f'请生成一张宽高比为 {w}:{h} 的图。' if zh else f'Generate one image with a width-to-height ratio of {w}:{h}.')
    else:
        parts.append('请生成一张图。' if zh else 'Generate one image.')
    if style not in content:
        parts.append(style)
    parts.append(content)
    if data['intent']=='match' and field('composition'):
        parts.append(field('composition'))
    if avoid:
        parts.append(('请避免' if zh else 'Avoid ')+avoid.rstrip('。.')+('。' if zh else '.'))
    result='\n\n'.join(parts)
    if '{{' in result or '}}' in result:
        raise ValueError('直用提示词不可含未填写的变量，请补全 variables 并写出完整中文')
    return result


def prepare(record,reference,palette,region=None):
    data=dict(record)
    data.pop("chat_en",None)
    data.pop("chat_zh",None)
    if reference:
        metrics=profile(reference,palette,region)
        if palette:
            data['palette']=metrics.pop('palette')
            data['palette_pct']=metrics.pop('palette_pct')
        old=data.get('observed')
        data['observed']={**(old if isinstance(old,dict) else {}),**metrics}
        words=tone_words(metrics['tone'])
        if words:
            data['tone_hint']=words
    data.setdefault('intent','match')
    if data['intent'] not in ('match','style'):
        raise ValueError('图片目标应为 match 或 style')
    variables=data.get('variables')
    def fill(m):
        value=variables.get(m[1]) if isinstance(variables,dict) else None
        return value.strip() if isinstance(value,str) and value.strip() else m[0]
    prompt=TOKEN.sub(fill,data['en'].strip())
    # Keep the editable template in JSON. en.txt is directly usable with supplied defaults.
    data['resolved_positive']=prompt
    if data.get('scope') in ('style','character'):
        data['chat_en']=data['en']
        data['chat_zh']=data['zh']
    elif any(k in data for k in ('style_zh','negative_zh','composition','composition_zh')):
        for k in ('style','negative','composition'):
            for name in (k,k+'_zh'):
                if name in data:
                    if not isinstance(data[name],str):
                        raise ValueError(name+' 需为字符串')
                    data[name]=data[name].strip()
            if bool(data.get(k))!=bool(data.get(k+'_zh')):
                raise ValueError(k+' 需要成对提供英文和中文')
        data['chat_en']=direct(data)
        data['chat_zh']=direct(data,True)
    return data


def workflow(spec):
    if spec.get('scope')=='character':
        method='仅保留角色外观，画法和场景按新要求指定，勿继承参考图配色统计。'
    elif spec.get('intent')=='style':
        method='按用户的新主体与动作重写内容。只取参考图的色彩、线条、光影和材质。优先使用兼容的风格参考节点或 IP-Adapter 风格条件，避免用原图深度或姿态锁死构图。'
    else:
        method='目标是贴近原图。用户提供原图且允许使用时，保持原画幅、不裁切，优先使用兼容的图生图工作流。常规扩散模型可从 0.25–0.40 的降噪试起，构图漂移则降低。必要时用兼容的 ControlNet 线稿或深度条件辅助轮廓，IP-Adapter 辅助画风。只用当前模型支持的节点。'
    import precision
    return method+precision.MODELS[spec.get('target_model','auto')]+'''
   - lora_candidates 仅按文件名筛选。检查底模及画法是否相符，未经选择不要自动加载。fine_contrast 为局部灰度差，仅在画面内容接近时辅助判断纹理。
   - 没有参考图时说明纯文字复原的限制。参考图需另附，不要将素材上传至未获授权的外部服务。
   - 正向提示以 positive 模板为准。短上下文模型优先用 short_prompt，将核心光色和主体放在前面，按实际编码器检查截断。tone_hint 仅辅助表达明暗。
   - layout 描述原图中物件数量、遮挡和位置。坐标为百分比，原点左上，向右、向下递增。按需要用区域条件或局部重绘修正，勿把坐标串直接当提示词。
   - 逐项核对主体占比、道具数量和相对位置，再检查线条和纹理。tone 中 luma 为 0–255 灰度均值，contrast 为标准差，bright_pct 和 dark_pct 分别统计 ≥210 和 <90 的面积百分比。luma_grid 按从左到右、从上到下排列九格。对比时先固定种子，单次只改一项；换主体后不必强求像素统计吻合。'''
