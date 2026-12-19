import numpy as np, pandas as pd
from sklearn.neighbors import BallTree
R=6371.0
def hav(lat1,lon1,lat2,lon2):
    p=np.pi/180; a=np.sin((lat2-lat1)*p/2)**2+np.cos(lat1*p)*np.cos(lat2*p)*np.sin((lon2-lon1)*p/2)**2
    return 2*R*np.arcsin(np.sqrt(a))

def multi_nbr(q, ref, K0=300, maxkm=30.0):
    """multi-scale neighbour features; never uses the query row's own locality"""
    tree=BallTree(np.radians(ref[["latitude","longitude"]].values),metric="haversine")
    rk=ref.locality_key.values; rp=np.log(ref.price_per_sqft.values); rb=ref.bhk.values; rs=np.log(ref.sqft.values)
    dist,idx=tree.query(np.radians(q[["latitude","longitude"]].values),k=min(K0,len(ref)))
    dist*=R; qk=q.locality_key.values; qb=q.bhk.values
    names=["n10_med","n30_med","n30_wavg","n100_med","n100_wavg","n30_std","d1_med","d1_cnt","d3_med","d3_cnt","d10_med","d10_cnt","bhk_med","dmin","d30","n30_p25","n30_p75","size_adj"]
    out=np.full((len(q),len(names)),np.nan)
    for i in range(len(q)):
        ok=(rk[idx[i]]!=qk[i])&(dist[i]<=maxkm); ii=idx[i][ok]; dd=dist[i][ok]
        if len(ii)<5: continue
        v=rp[ii]; w=1/(dd+0.3); r=[]
        r+= [np.median(v[:10]), np.median(v[:30]), np.average(v[:30],weights=w[:30]), np.median(v[:100]), np.average(v[:100],weights=w[:100]), v[:30].std()]
        for km in (1,3,10):
            m=dd<=km; r+=[np.median(v[m]) if m.sum()>=3 else np.nan, m.sum()]
        sb=(rb[ii[:100]]==qb[i]); r.append(np.median(v[:100][sb]) if sb.sum()>=3 else np.nan)
        r+=[dd.min(), dd[:30].max(), np.percentile(v[:30],25), np.percentile(v[:30],75)]
        # size-adjusted neighbour price: slope of log ppsf on log sqft among neighbours
        ls=rs[ii[:60]]; 
        if len(ls)>=10 and ls.std()>0.05:
            slope=np.polyfit(ls,v[:60],1)[0]; slope=np.clip(slope,-0.5,0.2); r.append(np.median(v[:60])+slope*(np.log(q.sqft.values[i])-np.median(ls)))
        else: r.append(np.nan)
        out[i]=r
    return pd.DataFrame(out,columns=names,index=q.index)

