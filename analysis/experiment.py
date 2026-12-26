"""Unit economics, experiment readout, habit test and forecast.  Run after build.py."""
import pathlib, numpy as np, pandas as pd
from scipy import stats
import statsmodels.api as sm, statsmodels.formula.api as smf
root = pathlib.Path(__file__).resolve().parents[1]; out = root/'outputs'
o = pd.read_parquet(root/'data'/'orders_clean.parquet')
ex = pd.read_parquet(root/'data'/'experiment.parquet')[['customer_id','experiment_group']]
cu = pd.read_csv(root/'data'/'raw'/'customers.csv')
ex = ex.merge(cu, on='customer_id', how='left')
def show(title, df):
    print(f'\n## {title}'); print(df.to_string()); df.to_csv(out/(title.replace(' ','_')+'.csv'))

# ---------- unit economics ----------
o['band'] = pd.cut(o.hr,[-1,3,5,9,13,17,21,23],labels=['00-04 night','04-06','06-10','10-14','14-18','18-22','22-24'])
o['cm_before_store'] = o.contribution + o.store_cost
o['cm_after_refunds'] = o.contribution - o.refunded_gmv
p = o[o.since_launch].copy()
agg = dict(orders=('order_id','size'), gmv=('gmv','mean'), discount=('discount','mean'), net_revenue=('net_revenue','mean'),
           rider=('rider_cost','mean'), packaging=('packaging_cost','mean'), store=('store_cost','mean'),
           cm=('contribution','mean'), cm_after_refunds=('cm_after_refunds','mean'))
show('margin by hour band', p.groupby('band',observed=True).agg(**agg).round(2))
show('margin by city night day', p.groupby(['city','is_night']).agg(**agg).round(2))
show('margin by band and city', p.pivot_table(index='band',columns='city',values='contribution',observed=True).round(2))
n = p[p.is_night]
st = n.groupby(['city','store_id']).agg(orders=('order_id','size'), var_cm=('cm_before_store','mean'), cm=('contribution','mean'), total_cm=('contribution','sum'))
days = n.order_date.nunique(); st['orders_per_night']=st.orders/days
st['breakeven_orders_per_night']=2300/st.var_cm
show('night store economics', st.round(2))
show('night margin by group', n.groupby('experiment_group').agg(**agg).round(2))
wk = p.groupby(['week','is_night']).agg(orders=('order_id','size'), cm=('contribution','mean'), total_cm=('contribution','sum'))
show('weekly margin', wk.round(2))
print('night total contribution', n.contribution.sum(), 'after refunds', n.cm_after_refunds.sum(), 'days', days,
      'store cost', n.store_cost.sum(), 'var', n.cm_before_store.sum())

# ---------- randomisation ----------
c = ex.experiment_group.value_counts()
chi = stats.chisquare([c['control'], c['free_delivery']])
print('\nSRM', c.to_dict(), 'p=', chi.pvalue)
def per_user(d):
    u = d.groupby('customer_id').agg(orders=('order_id','size'), night=('is_night','sum'), gmv=('gmv','sum'),
        cm=('contribution','sum'), var_cm=('cm_before_store','sum'), cm_ref=('cm_after_refunds','sum'), fee=('delivery_fee','sum'))
    return ex.set_index('customer_id').join(u).fillna({k:0 for k in u.columns})
pre = per_user(o[~o.since_launch]); post = per_user(p)
post['night_conv']=(post.night>0).astype(float); post['day']=post.orders-post.night
ng = n.groupby('customer_id').agg(night_gmv=('gmv','sum'), night_cm=('contribution','sum'), night_var_cm=('cm_before_store','sum'))
post = post.join(ng).fillna({'night_gmv':0,'night_cm':0,'night_var_cm':0})
def diff(df, col):
    a=df[df.experiment_group=='control'][col]; b=df[df.experiment_group=='free_delivery'][col]
    d=b.mean()-a.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b))
    # delta-method CI for relative lift
    r=b.mean()/a.mean(); se_r=abs(r)*np.sqrt(b.var()/len(b)/b.mean()**2 + a.var()/len(a)/a.mean()**2)
    return dict(control=a.mean(), free=b.mean(), diff=d, ci_low=d-1.96*se, ci_high=d+1.96*se,
                lift_pct=100*(r-1), lift_low=100*(r-1-1.96*se_r), lift_high=100*(r-1+1.96*se_r), p=2*stats.norm.sf(abs(d/se)))
def ratio(df,num,den):  # per-order metric, users as the unit
    res={}
    for g,x in df.groupby('experiment_group'):
        R=x[num].sum()/x[den].sum(); v=np.var(x[num]-R*x[den],ddof=1)/len(x)/x[den].mean()**2; res[g]=(R,v)
    (a,va),(b,vb)=res['control'],res['free_delivery']; d=b-a; se=np.sqrt(va+vb); sr=np.sqrt(vb/a**2+va*b**2/a**4)
    return dict(control=a,free=b,diff=d,ci_low=d-1.96*se,ci_high=d+1.96*se,lift_pct=100*d/a,
                lift_low=100*(d/a-1.96*sr),lift_high=100*(d/a+1.96*sr),p=2*stats.norm.sf(abs(d/se)))
show('pre period balance', pd.DataFrame({k:diff(pre,k) for k in ['orders','gmv','cm']}).T.round(4))
print('city balance p', stats.chi2_contingency(pd.crosstab(ex.experiment_group, ex.city)).pvalue,
      'signup balance p', stats.ks_2samp(pd.to_datetime(ex[ex.experiment_group=='control'].signup_date).astype('int64'),
                                         pd.to_datetime(ex[ex.experiment_group!='control'].signup_date).astype('int64')).pvalue)
eff = {'night conversion':diff(post,'night_conv'), 'night orders per user':diff(post,'night'), 'day orders per user':diff(post,'day'),
 'all orders per user':diff(post,'orders'), 'night AOV':ratio(post,'night_gmv','night'), 'all AOV':ratio(post,'gmv','orders'),
 'night CM per order':ratio(post,'night_cm','night'), 'night CM per user':diff(post,'night_cm'),
 'night CM per user before store cost':diff(post,'night_var_cm'), 'total CM per user':diff(post,'cm'),
 'total CM per user before store cost':diff(post,'var_cm'), 'total CM per user after refunds':diff(post,'cm_ref')}
show('experiment effects', pd.DataFrame(eff).T.round(4))

# ---------- novelty ----------
rows=[]
for w,d in p.groupby('week'):
    u=ex[['customer_id','experiment_group']].set_index('customer_id').join(d[d.is_night].groupby('customer_id').size().rename('n')).fillna({'n':0})
    rows.append(dict(week=int(w), **diff(u,'n')))
nov=pd.DataFrame(rows).set_index('week'); show('novelty by week', nov.round(4))
panel=p[p.is_night].groupby(['customer_id','week']).size()
idx=pd.MultiIndex.from_product([ex.customer_id, range(9,17)],names=['customer_id','week'])
pn=panel.reindex(idx,fill_value=0).rename('n').reset_index().merge(ex[['customer_id','experiment_group']])
pn['t']=(pn.experiment_group=='free_delivery').astype(int); pn['w']=pn.week-9
m=smf.ols('n ~ t*w',pn).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(pn.customer_id)[0]})
print('novelty trend (treatment x week)', m.params['t:w'], m.conf_int().loc['t:w'].tolist(), 'p', m.pvalues['t:w'])

# ---------- habit ----------
adopt = post.night>0
h = pd.DataFrame({'adopter':adopt,'pre_day_per_week':pre.orders/8,'post_day_per_week':post.day/8,
                  'post_all_per_week':post.orders/8})
show('habit adopters vs others', h.groupby('adopter').mean().assign(users=h.groupby('adopter').size()).round(4))
ch = h.post_day_per_week-h.pre_day_per_week
a,b = ch[h.adopter], ch[~h.adopter]; se=np.sqrt(a.var()/len(a)+b.var()/len(b))
print('DiD day orders/week', a.mean()-b.mean(), '+/-', 1.96*se)
# night retention: of users with a night order in week w, share ordering at night again in week w+1
s={w:set(g.customer_id) for w,g in n.groupby('week')}
show('night week to week retention', pd.DataFrame([dict(week=int(w), users=len(s[w]), retained_pct=100*len(s[w]&s[w+1])/len(s[w])) for w in sorted(s) if w+1 in s]).set_index('week').round(2))

# ---------- 4-week night demand forecast ----------
dn = n.groupby(['order_date','city']).size().unstack(fill_value=0); dn.index=pd.to_datetime(dn.index)
def fc(train, idx):
    dow = train.groupby(train.index.dayofweek).mean()/train.mean()
    level = (train/ dow.reindex(train.index.dayofweek).values).tail(21).mean()
    return pd.DataFrame(level.values[None,:]*dow.reindex(idx.dayofweek).values, index=idx, columns=train.columns)
bt = fc(dn[:-14], dn.index[-14:]); err=(dn[-14:]-bt)
print('\nbacktest MAPE total %', (err.sum(axis=1).abs()/dn[-14:].sum(axis=1)).mean()*100)
naive = dn[-21:-14]; naive = pd.DataFrame(np.tile(naive.values,(2,1)), index=dn.index[-14:], columns=dn.columns)
print('seasonal naive MAPE %', ((dn[-14:]-naive).sum(axis=1).abs()/dn[-14:].sum(axis=1)).mean()*100)
fut = pd.date_range(dn.index.max()+pd.Timedelta('1D'), periods=28)
f = fc(dn, fut); sd = (dn.sum(axis=1)-fc(dn,dn.index).sum(axis=1)).std()
f['total']=f.sum(axis=1); f['low_95']=f.total-1.96*sd; f['high_95']=f.total+1.96*sd
f.index.name='date'; f.round(1).to_csv(out/'night_forecast.csv')
print(f.resample('7D').sum().round(0).to_string())
