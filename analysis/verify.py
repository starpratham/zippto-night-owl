"""Independent pandas re-computation of the 12 answers straight from the raw CSVs."""
import pathlib, pandas as pd, numpy as np
R = pathlib.Path(__file__).resolve().parents[1]/'data'/'raw'
o = pd.read_csv(R/'orders.csv', dtype={'order_id':str})
print('Q11', o.created_at.str.endswith('Z').sum())
t = pd.to_datetime(o.created_at.str.replace('T',' ').str.rstrip('Z')); t = t.where(~o.created_at.str.endswith('Z'), t+pd.Timedelta(minutes=330)); o['t']=t
o['city']=o.city.str.strip().str.lower().map({'mumbai':'Mumbai','bombay':'Mumbai','bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'})
k = o.drop_duplicates(['order_id','status']); print('Q10', len(o)-len(k)); k=k[~k.is_test]
ref = k[k.status=='REFUNDED'].assign(oid=lambda x:x.order_id.str[:-2]).set_index('oid').gmv.mul(-1)
d = k[k.status=='DELIVERED'].copy(); d['ref']=d.order_id.map(ref).fillna(0); print('Q1', len(d))
d=d[d.t>='2026-09-28']; d['night']=d.t.dt.hour<4
print('Q2', (d.gmv-d.ref).groupby(d.city).sum().sort_values(ascending=False).round(2).to_dict())
print('Q3', round(100*d.night.mean(),2)); print('Q4', d.groupby('night').gmv.mean().round(2).to_dict())
print('Q5', (d.delivered_minutes<=d.promised_minutes).groupby(d.night).mean().mul(100).round(2).to_dict())
rider=pd.read_csv(R/'cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
v = .22*(d.gmv-d.discount)+d.delivery_fee-d.t.dt.hour.map(rider)-7
days=(d.t.dt.normalize().max()-pd.Timestamp('2026-09-28')).days+1; store=2300*16*days
print('Q6', {True: round((v[d.night].sum()-store)/d.night.sum(),2), False: round(v[~d.night].mean(),2)})
g=d[d.night].assign(v=v[d.night]); g['s']=2300/g.groupby(['store_id',g.t.dt.date]).order_id.transform('size')
print('Q7', (g.v-g.s).groupby(g.city).mean().round(2).sort_values().to_dict())
c=d[d.night].customer_id.value_counts(); print('Q8', round(100*(c>=2).mean(),2))
s=d.groupby('night')[['ref','gmv']].sum(); print('Q9', (100*s.ref/s.gmv).round(3).to_dict())
e=pd.read_csv(R/'experiment_assignment.csv'); per=e.customer_id.map(c).fillna(0).groupby(e.experiment_group).mean(); print('Q12', per.round(4).to_dict(), round(100*(per['free_delivery']/per['control']-1),2))
