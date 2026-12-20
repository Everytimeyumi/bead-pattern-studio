"""Photo-faithful palette refinement and edge-aware, linear-light bead mixing."""
import numpy as np
import cv2

def refine_palette(values, palette, initial, weights, iterations=5):
    """Weighted Lloyd refinement constrained to real palette entries."""
    selected=np.asarray(initial,dtype=int)
    for _ in range(iterations):
        labels=np.concatenate([np.argmin(((v[:,None]-palette[selected])**2).sum(2),axis=1) for v in np.array_split(values,max(1,(len(values)+2047)//2048))])
        updated=[]
        for i,old in enumerate(selected):
            region=labels==i
            if not region.any():
                updated.append(int(old));continue
            mean=np.average(values[region],axis=0,weights=weights[region])
            updated.append(int(np.argmin(((palette-mean)**2).sum(1))))
        updated=np.unique(updated)
        if np.array_equal(selected,updated):break
        selected=updated
    return selected

def linear(rgb):
    rgb=np.asarray(rgb,dtype=np.float32)/255
    return np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)

def mix_photo(rgb, active, palette_rgb, selected, base, detail):
    """Mix existing bead colors in linear light; never diffuse across silhouettes.

    Protection is strongest on fine facial landmarks and sharp image edges.
    No skin hue thresholds: darker skin and different lighting use the same path.
    """
    source=linear(rgb);choices=linear(palette_rgb[selected]);work=source.copy()
    result=base.copy();h,w=active.shape
    source_lab=cv2.cvtColor(np.asarray(rgb,dtype=np.float32)/255,cv2.COLOR_RGB2LAB)
    choice_lab=cv2.cvtColor(np.asarray(palette_rgb[selected],dtype=np.float32).reshape(1,-1,3)/255,cv2.COLOR_RGB2LAB).reshape(-1,3)
    luminance=(source @ np.array([.2126,.7152,.0722])).astype(np.float32)
    gx=cv2.Sobel(luminance,cv2.CV_32F,1,0,ksize=3)
    gy=cv2.Sobel(luminance,cv2.CV_32F,0,1,ksize=3)
    strength=np.clip(1-np.hypot(gx,gy)*1.8,.2,.9)
    for y in range(h):
        direction=1 if y%2==0 else -1
        for x in (range(w) if direction==1 else range(w-1,-1,-1)):
            if not active[y,x] or detail[y,x]:continue
            # Preserve nearest perceptual mapping unless mixing improves average
            # light reproduction; clipped error prevents high contrast speckles.
            d=((choices-work[y,x])**2*np.array([.3,.5,.2])).sum(1)
            perceptual=((choice_lab-source_lab[y,x])**2).sum(1)
            d[perceptual>perceptual.min()+220]=np.inf
            index=int(d.argmin());result[y,x]=selected[index]
            error=np.clip(work[y,x]-choices[index],-.12,.12)*strength[y,x]
            for dx,dy,weight in [(direction,0,7/16),(-direction,1,3/16),(0,1,5/16),(direction,1,1/16)]:
                nx,ny=x+dx,y+dy
                if 0<=nx<w and ny<h and active[ny,nx] and not detail[ny,nx]:
                    if np.linalg.norm(source[ny,nx]-source[y,x])<.16:
                        work[ny,nx]+=error*weight
    return result
