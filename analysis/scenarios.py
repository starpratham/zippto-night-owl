"""Night scenarios and robustness checks.  Run after build.py."""
import pathlib, numpy as np, pandas as pd, statsmodels.formula.api as smf
root = pathlib.Path(__file__).resolve().parents[1]
o = pd.read_parquet(root/'data'/'orders_clean.parquet'); ex = pd.read_parquet(root/'data'/'experiment.parquet')[['customer_id','experiment_group']]
n = o[o.since_launch & o.is_night]; days = n.order_date.nunique(); U = len(ex); Uc = (ex.experiment_group=='control').sum()
def scen(name, orders, var_per_order, cities, stores):
    cost = 2300*stores*days; tot = orders*var_per_order - cost
    return dict(scenario=name, night_orders=round(orders), cm_total=round(tot), cm_per_order=round(tot/orders,2), cm_annualised=round(tot*365/days))
rows=[scen('As run (half free)', len(n), (n.contribution+n.store_cost).mean(), None, 16)]
ctl = n[n.experiment_group=='control']; fre = n[n.experiment_group=='free_delivery']
def v(d): return (d.net_revenue-d.rider_cost-d.packaging_cost).mean()
for label, d, scale in [('Charge Rs25 to all, 4 cities', ctl, U/Uc), ('Free for all, 4 cities', fre, U/(U-Uc))]:
    rows.append(scen(label, len(d)*scale, v(d), None, 16))
big = ['Bengaluru','Mumbai']
rows.append(scen('Charge Rs25, Bengaluru + Mumbai only', ctl.city.isin(big).sum()*U/Uc, v(ctl[ctl.city.isin(big)]), big, 8))
last = ctl[ctl.week>=14]
rows.append(scen('Charge Rs25, Bengaluru + Mumbai, weeks 14-16 run rate', last.city.isin(big).sum()*U/Uc*days/last.order_date.nunique(), v(last[last.city.isin(big)]), big, 8))
rows.append(dict(scenario='Close nights', night_orders=0, cm_total=0, cm_per_order=0, cm_annualised=0))
s=pd.DataFrame(rows); s.to_csv(root/'outputs'/'scenarios.csv', index=False); print(s.to_string(index=False))
for c in big:
    d=ctl[ctl.city==c]; orders=len(d)*U/Uc; print(c,'fee-all total', round(orders*v(d)-2300*4*days), 'per order', round(v(d)-2300*4*days/orders,2))
# covariate-adjusted night orders per user (pre-period orders, signup date, city)
cu = pd.read_csv(root/'data'/'raw'/'customers.csv', parse_dates=['signup_date'])
u = ex.merge(cu, on='customer_id')
u['night'] = u.customer_id.map(n.groupby('customer_id').size()).fillna(0)
u['pre'] = u.customer_id.map(o[~o.since_launch].groupby('customer_id').size()).fillna(0)
u['age'] = (pd.Timestamp('2026-09-28')-u.signup_date).dt.days
m = smf.ols('night ~ C(experiment_group) + pre + age + C(city)', u).fit(cov_type='HC1')
k='C(experiment_group)[T.free_delivery]'; print('adjusted diff', m.params[k], m.conf_int().loc[k].tolist())
print(u.groupby('experiment_group').age.mean())
print(o[o.since_launch].groupby('is_night')[['promised_minutes','delivered_minutes','on_time']].mean())
