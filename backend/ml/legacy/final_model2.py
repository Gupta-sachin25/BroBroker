"""Final model v2: B-source listings, log(price) target, multi-scale neighbour features (never from the listing's own locality)."""
import numpy as np, pandas as pd, joblib, warnings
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
# honest test: unseen localities
tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=7).split(D,groups=D.locality_key))
Dtr,Dte=D.iloc[tr].reset_index(drop=True),D.iloc[te].reset_index(drop=True)
m=model().fit(X_of(Dtr,multi_nbr(Dtr,Dtr)),np.log(Dtr.price)); p=np.exp(m.predict(X_of(Dte,multi_nbr(Dte,Dtr)))); a=Dte.price.values
ape=np.abs(p-a)/a; ql,qh=np.quantile(a/p,[.1,.9])
print("HELD-OUT LOCALITIES: R2(price)=%.3f R2(log)=%.3f typical error=%.1f%% within20=%.0f%% within30=%.0f%%  fair range x%.2f-x%.2f"%(r2_score(a,p),r2_score(np.log(a),np.log(p)),100*np.median(ape),100*(ape<.2).mean(),100*(ape<.3).mean(),ql,qh))
# final model on all B rows
F=multi_nbr(D,D); X=X_of(D,F); final=model().fit(X,np.log(D.price))
joblib.dump({"model":final,"features":list(X.columns),"fair_low":float(ql),"fair_high":float(qh)},W+"/brokerzero_final_model_v2.joblib")
# dataset with the new features (A rows keep NaN: they have no true coordinates)
out=ALL.merge(pd.concat([D[["listing_id"]],F.reset_index(drop=True)],axis=1),on="listing_id",how="left")
out.to_csv(W+"/brokerzero_improved_v2.csv",index=False); print("saved",out.shape)
