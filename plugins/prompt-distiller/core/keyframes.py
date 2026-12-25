"""Bounded local contact sampling with change and time coverage."""
import cv2


def choose(cap,first,last,limit):
    probes=min(last-first+1,limit*4)
    candidates={}
    for i in sorted({round(first+j*(last-first)/max(1,probes-1)) for j in range(probes)}):
        cap.set(cv2.CAP_PROP_POS_FRAMES,i)
        ok,frame=cap.read()
        if ok:
            candidates[i]=cv2.resize(frame,(96,54),interpolation=cv2.INTER_AREA)
    if not candidates:
        return []
    def delta(i,j):
        diff=cv2.absdiff(candidates[i],candidates[j])
        return diff.mean()+20*(diff>20).mean()
    keep=[min(candidates)]
    # Preserve return to the initial pose at the end of a dynamic take.
    end=max(candidates)
    if any(delta(i,keep[0])>=2.0 for i in candidates):
        keep.append(end)
    while len(keep)<limit:
        useful=[]
        for i in candidates.keys()-set(keep):
            gap=min(abs(i-j) for j in keep)/max(1,last-first)
            change=min(delta(i,j) for j in keep)
            if change>=2.0:
                useful.append((change**.5*(gap+.06),i))
        if not useful:
            break
        keep.append(max(useful)[1])
    return sorted(keep)
