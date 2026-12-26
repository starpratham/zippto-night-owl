# Run with:  python app.py
import pathlib, subprocess, sys
from streamlit import runtime

THEME = """[theme]
base = "dark"
primaryColor = "#8B7CF6"
backgroundColor = "#0F1225"
secondaryBackgroundColor = "#1A1F3A"
textColor = "#E8E9F3"
"""

if __name__ == "__main__" and not runtime.exists():   # started with "python app.py"
    app = pathlib.Path(__file__).resolve()
    config = app.parent / ".streamlit" / "config.toml"
    config.parent.mkdir(exist_ok=True)
    config.write_text(THEME)
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(app)], cwd=app.parent))

import pandas as pd, plotly.express as px, streamlit as st
st.set_page_config(page_title="Zippto Night Owl", layout="wide")
BANDS = ['00-04 night','04-06','06-10','10-14','14-18','18-22','22-24']

@st.cache_data
def load():
    o = pd.read_parquet('data/orders_clean.parquet')
    o['hour_band'] = pd.cut(o.hr, [-1,3,5,9,13,17,21,23], labels=BANDS).astype(str)
    o['on_time'] = o.on_time.astype(float)
    return o
o = load()

st.title("Zippto Night Owl: are nights worth it?")
s = st.sidebar
weeks = s.slider("Week (week 1 = 3 Aug; night launch = week 9)", 1, 16, (9, 16))
cities = s.multiselect("City", sorted(o.city.unique()), placeholder="All cities")
bands = s.multiselect("Hour band (IST)", BANDS, placeholder="All hours")
groups = s.multiselect("Experiment group", ['control','free_delivery'], placeholder="Both groups")
cost_view = s.radio("Margin view", ["After night store cost", "Before night store cost", "After store cost and refunds"])

f = o[o.week.between(*weeks)]
if cities: f = f[f.city.isin(cities)]
if bands: f = f[f.hour_band.isin(bands)]
if groups: f = f[f.experiment_group.isin(groups)]
if f.empty:
    st.warning("No orders match these filters."); st.stop()
f = f.assign(margin={"After night store cost": f.contribution,
                     "Before night store cost": f.contribution + f.store_cost,
                     "After store cost and refunds": f.contribution - f.refunded_gmv}[cost_view])

def repeat_rate(d):
    c = d.customer_id.value_counts()
    return 100 * (c >= 2).mean()

def card(col, label, value, color):
    col.markdown(
        f"""<div style="background:#1A1F3A; border-left:6px solid {color}; border-radius:12px;
        padding:16px 20px; margin-bottom:12px;">
        <div style="font-size:14px; color:#A5ACC9;">{label}</div>
        <div style="font-size:30px; font-weight:700; color:#FFFFFF;">{value}</div></div>""",
        unsafe_allow_html=True)

k = st.columns(3) + st.columns(3)
card(k[0], "📦 Delivered orders", f"{len(f):,}", "#8B7CF6")
card(k[1], "💰 GMV", f"₹{f.gmv.sum()/1e7:,.2f} Cr", "#38BDF8")
card(k[2], "🛒 Average order value", f"₹{f.gmv.mean():,.0f}", "#FBBF24")
card(k[3], "📈 Margin per order", f"₹{f.margin.mean():,.2f}", "#34D399" if f.margin.mean() >= 0 else "#F87171")
card(k[4], "🔁 Repeat rate", f"{repeat_rate(f):.1f}%", "#F472B6")
card(k[5], "⏱️ On-time", f"{100*f.on_time.mean():.1f}%", "#2DD4BF")

def summary(by):
    g = f.groupby(by, observed=True)
    t = g.agg(orders=('order_id','size'), gmv=('gmv','sum'), aov=('gmv','mean'), margin_per_order=('margin','mean'),
              total_margin=('margin','sum'), on_time_pct=('on_time','mean'))
    t['on_time_pct'] *= 100
    per_customer = f.groupby([by,'customer_id'], observed=True).size()
    t['repeat_pct'] = per_customer.ge(2).groupby(level=0, observed=True).mean() * 100
    return t.reset_index().round(2)

by_week = summary('week'); by_band = summary('hour_band'); by_group = summary('experiment_group')
a, b = st.columns(2)
a.plotly_chart(px.bar(by_week, x='week', y='orders', title="Orders by week", color_discrete_sequence=['#8B7CF6']), width='stretch')
b.plotly_chart(px.line(by_week, x='week', y='margin_per_order', markers=True, title="Margin per order by week (₹)", color_discrete_sequence=['#FBBF24']), width='stretch')
a, b = st.columns(2)
by_band['result'] = by_band.margin_per_order.map(lambda v: 'Profit' if v >= 0 else 'Loss')
a.plotly_chart(px.bar(by_band, x='hour_band', y='margin_per_order', color='result', color_discrete_map={'Profit':'#34D399','Loss':'#F87171'},
                      category_orders={'hour_band':BANDS}, title="Margin per order by hour band (₹)"), width='stretch')
by_band = by_band.drop(columns='result')
night = f[f.is_night & f.since_launch]
if len(night):
    nw = night.groupby(['week','experiment_group']).size().rename('night_orders').reset_index()
    sizes = {'control': 20902, 'free_delivery': 21098}
    nw['per_assigned_user'] = nw.night_orders / nw.experiment_group.map(sizes)
    b.plotly_chart(px.line(nw, x='week', y='per_assigned_user', color='experiment_group', markers=True,
                           title="Night orders per assigned user (lift fades)",
                           color_discrete_map={'control':'#94A3B8','free_delivery':'#FBBF24'}), width='stretch')
    if cities or bands:
        b.caption("With city or hour filters, the numerator is filtered but the denominator is all assigned users.")

st.subheader("Experiment groups")
st.dataframe(by_group, hide_index=True, width='stretch')

st.subheader("Drill down: city → store → day → orders")
st.dataframe(summary('city'), hide_index=True, width='stretch')
city = st.selectbox("City to open", sorted(f.city.unique()))
fc = f[f.city == city]
f_all, f = f, fc
st.dataframe(summary('store_id'), hide_index=True, width='stretch')
store = st.selectbox("Store to open", sorted(fc.store_id.unique()))
f = fc[fc.store_id == store]
st.dataframe(summary('order_date'), hide_index=True, width='stretch')
day = st.selectbox("Day to open", sorted(f.order_date.astype(str).unique(), reverse=True))
cols = ['order_id','ts_ist','hour_band','experiment_group','gmv','discount','delivery_fee','refunded_gmv','promised_minutes','delivered_minutes','rider_cost','store_cost','margin']
st.dataframe(f[f.order_date.astype(str) == day][cols], hide_index=True, width='stretch')
