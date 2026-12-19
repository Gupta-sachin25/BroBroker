"""Held-out metrics (unseen localities) for the v2 model: overall + by city. Writes model_card.json and model_error_by_city.csv"""
import numpy as np, pandas as pd, json, warnings
warnings.filterwarnings("ignore")
from sklearn.model_selection import GroupShuffleSplit
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import TargetEncoder, OrdinalEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import r2_score
from nbr import hav, multi_nbr
W="/home/claude/work"
ALL=pd.read_csv(W+"/brokerzero_improved.csv")
D=ALL[ALL.source=="B_challenge"].reset_index(drop=True); D["posted_by"]=D.posted_by.fillna("NA")
cen=D.groupby("city")[["latitude","longitude"]].median()
D["dist_center_km"]=hav(D.latitude,D.longitude,D.city.map(cen.latitude),D.city.map(cen.longitude)); D["logsqft"]=np.log(D.sqft)
cat=["city_model","posted_by"]; base_num=["sqft","logsqft","bhk","resale","under_construction","ready_to_move","rera","latitude","longitude","dist_center_km"]
def model():
    pre=ColumnTransformer([("c",OrdinalEncoder(handle_unknown="use_encoded_value",unknown_value=-1),cat),("l",TargetEncoder(),["locality_model"])],remainder="passthrough")
    return Pipeline([("p",pre),("m",HistGradientBoostingRegressor(loss="absolute_error",max_iter=700,learning_rate=.05,categorical_features=[0,1],random_state=7))])
def X_of(df,F): return pd.concat([df[cat+["locality_model"]+base_num],F],axis=1)
tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=7).split(D,groups=D.locality_key))
Dtr,Dte=D.iloc[tr].reset_index(drop=True),D.iloc[te].reset_index(drop=True)
m=model().fit(X_of(Dtr,multi_nbr(Dtr,Dtr)),np.log(Dtr.price)); p=np.exp(m.predict(X_of(Dte,multi_nbr(Dte,Dtr)))); a=Dte.price.values
ape=np.abs(p-a)/a
card={"model":"HistGradientBoostingRegressor (absolute-error loss), target log(price)","training_rows":int(len(D)),"test_rows":int(len(Dte)),
 "test_design":"split by locality: test localities never appear in training",
 "r2_price":round(r2_score(a,p),3),"r2_log_price":round(r2_score(np.log(a),np.log(p)),3),
 "mae_inr":int(np.mean(np.abs(p-a))),"median_abs_pct_error":round(float(np.median(ape))*100,1),
 "within_20pct":round(float((ape<.2).mean())*100,1),"within_30pct":round(float((ape<.3).mean())*100,1),
 "fair_range_ratio_low_high":[round(float(x),2) for x in np.quantile(a/p,[.1,.9])],
 "data_type":"asking prices from listings (not registered transaction prices)",
 "data_dates":"listing files carry no dates; treat as a historical snapshot"}
rows=[]
for c in Dte.city.value_counts().index:
    mk=(Dte.city==c).values
    if mk.sum()<100: continue
    rows.append({"city":c,"test_rows":int(mk.sum()),"median_abs_pct_error":round(float(np.median(ape[mk]))*100,1),"within_20pct":round(float((ape[mk]<.2).mean())*100,0),"mae_inr":int(np.mean(np.abs(p[mk]-a[mk])))})
pd.DataFrame(rows).to_csv(W+"/model_error_by_city.csv",index=False)
json.dump(card,open(W+"/model_card.json","w"),indent=1); print(json.dumps(card,indent=1)); print(pd.DataFrame(rows))
