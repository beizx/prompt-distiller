"""Local video evidence. All times in the original clip, estimates between samples only."""
import math

GOALS={'full':'动作、镜头与画风','motion':'主体动作','camera':'运镜与构图','shots':'逐镜分镜'}

def transition(a,b):
    """Estimate apparent image motion, not the camera pose. Reject weak or local tracks."""
    import cv2
    import numpy as np
    shape=(256,144)
    a,b=(cv2.resize(f,shape,interpolation=cv2.INTER_AREA) for f in (a,b))
    change=float(cv2.absdiff(a,b).mean())
    delta={'change':round(change,1),'state':'uncertain'}
    if change<2:
        return dict(delta,state='similar')
    def hist(frame):
        return cv2.calcHist([frame],[0,1,2],None,[8]*3,[0,256]*3)
    distance=cv2.compareHist(hist(a),hist(b),cv2.HISTCMP_BHATTACHARYYA)
    if change>=35 and distance>.78:
        return dict(delta,state='possible_cut')
    a,b=(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in (a,b))
    points=cv2.goodFeaturesToTrack(a,120,.015,7)
    if points is None or len(points)<12:
        return delta
    moved,ok,err=cv2.calcOpticalFlowPyrLK(a,b,points,None)
    if moved is None:
        return delta
    good=(ok.ravel()==1)&(err.ravel()<18)
    if good.sum()<10:
        return delta
    x,y=points[good,0],moved[good,0]
    matrix,mask=cv2.estimateAffinePartial2D(x,y,ransacReprojThreshold=2)
    if matrix is None or mask.mean()<.65:
        return delta
    covered=x[mask.ravel()==1]
    if len(covered)<10 or np.any(np.ptp(covered,axis=0)<np.array(shape)*.45):
        return delta
    center=np.array(shape)*.5
    drift=(matrix[:,:2]@center+matrix[:,2]-center)/shape*100
    scale=float(np.hypot(*matrix[:,0]))
    if not .65<scale<1.5:
        return delta
    return dict(delta,state='tracked',dx_pct=round(float(drift[0]),2),dy_pct=round(float(drift[1]),2),
                scale=round(scale,3),tracks=len(covered))

def describe(out,samples,make_sheet):
    import cv2
    import numpy as np
    cols=min(4,math.ceil(math.sqrt(len(samples))))
    sheet=None
    if make_sheet:
        sheet=np.full((math.ceil(len(samples)/cols)*218,cols*320,3),22,dtype=np.uint8)
    transitions=[]
    prev=None
    for i,(time,name) in enumerate(samples):
        frame=cv2.imdecode(np.fromfile(out/name,dtype=np.uint8),cv2.IMREAD_COLOR)
        if prev is not None:
            transitions.append(dict(interval=[samples[i-1][0],time],**transition(prev,frame)))
        prev=frame
        if sheet is not None:
            h,w=frame.shape[:2]
            factor=min(312/w,184/h)
            w,h=max(1,round(w*factor)),max(1,round(h*factor))
            xx=(i%cols)*320
            yy=(i//cols)*218
            x,y=xx+(320-w)//2,yy+(190-h)//2
            sheet[y:y+h,x:x+w]=cv2.resize(frame,(w,h),interpolation=cv2.INTER_AREA)
            cv2.putText(sheet,f'{i+1:02d}   {time:.3f}s',(xx+12,yy+209),
                        cv2.FONT_HERSHEY_SIMPLEX,.52,(215,225,235),1,cv2.LINE_AA)
    info={'transitions':transitions}
    if sheet is not None:
        ok,encoded=cv2.imencode('.jpg',sheet,[cv2.IMWRITE_JPEG_QUALITY,90])
        if ok:
            (out/'overview.jpg').write_bytes(encoded.tobytes())
            info['overview']='overview.jpg'
    return info

def timestamp(value):
    ms=round(value*1000)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'

def exports(record):
    """Generate human-readable shot cards and a subtitle track for NLE previews."""
    shots=record.get('shots')
    if shots is None:
        return {}
    if not isinstance(shots,list) or not 1<=len(shots)<=200:
        raise ValueError('shots 需有 1–200 段分镜')
    md=['# '+ ' '.join(record['title'].split()),'','时间为原片秒数。镜头描述基于取样，未核实的动作需标明推测。','']
    srt=[]
    last=0
    for i,shot in enumerate(shots,1):
        if not isinstance(shot,dict):
            raise ValueError('分镜需要 start、end、zh、en')
        start,end=shot.get('start'),shot.get('end')
        if (not all(type(t) in (float,int) and 0<=t<360000 for t in (start,end))
                or start<last or round(end*1000)<=round(start*1000)):
            raise ValueError(f'第 {i} 段时间无效或与上一段重叠')
        last=end
        def field(k):
            v=shot.get(k,'')
            if not isinstance(v,str) or (k in ('zh','en') and not v.strip()):
                raise ValueError(f'第 {i} 段需填有效的 {k}')
            return ' '.join(v.split())
        zh,en,camera=field('zh'),field('en'),field('camera')
        md.extend([f'## {i:02} · {start:.3f}–{end:.3f} s','',zh,'',en,''])
        if camera:
            md.extend(['镜头　'+camera,''])
        srt.extend([str(i),f'{timestamp(start)} --> {timestamp(end)}',zh.replace('-->','→'),''])
    return {'分镜.md':'\n'.join(md),'分镜说明.srt':'\n'.join(srt)+'\n'}
