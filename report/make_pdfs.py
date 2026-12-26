"""Builds report/Zippto_Night_Owl_Report.pdf and report/CFO_Memo.pdf.  Run from repo root after the analysis scripts."""
import pathlib, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet; from reportlab.lib import colors; from reportlab.lib.pagesizes import A4
root=pathlib.Path(__file__).resolve().parents[1]; out=root/'outputs'; rep=root/'report'
S=getSampleStyleSheet(); S['BodyText'].fontSize=10.5; S['BodyText'].leading=14
R=lambda t:str(t).replace('₹','Rs ').replace('−','-')
P=lambda t,s='BodyText':Paragraph(R(t),S[s]); H=lambda t:P(t,'Heading2')
B=lambda items:[Paragraph(R(x),S['BodyText'],bulletText='•') for x in items]
def T(rows,widths=None):
    data=[[Paragraph(R(c),S['BodyText']) for c in r] for r in rows]
    t=Table(data,colWidths=widths,repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.lightgrey),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#f0f0f0')),('VALIGN',(0,0),(-1,-1),'TOP')])); return t
def doc(name,story,m=50): SimpleDocTemplate(str(rep/name),pagesize=A4,leftMargin=m,rightMargin=m,topMargin=40,bottomMargin=40,title=name[:-4].replace('_',' ')).build(story)

nov=pd.read_csv(out/'novelty_by_week.csv')
fig,ax=plt.subplots(figsize=(7,2.8)); ax.errorbar(nov.week,nov.lift_pct,yerr=[nov.lift_pct-nov.lift_low,nov.lift_high-nov.lift_pct],marker='o',capsize=3,color='#2563eb')
ax.axhline(0,color='grey',lw=1); ax.set_xlabel('Week (launch = 9)'); ax.set_ylabel('Lift in night orders/user (%)'); ax.set_title('Free-delivery lift by week, 95% CI'); fig.tight_layout(); fig.savefig(rep/'novelty.png',dpi=180)

# ---- CFO memo (one page) ----
memo=[P('CFO memo: Night Owl delivery (00:00–04:00)','Title'),
 P('<b>Decision.</b> Do not scale nights as they run today, and do not roll out free delivery. (1) Charge the ₹25 night fee to everyone now. (2) Close night delivery in Gurugram and Hyderabad. (3) Keep Bengaluru. (4) Give Mumbai four weeks to show it can cover its store cost, then decide.'),
 H('Evidence (28 Sep to 22 Nov, delivered orders)'),
 *B(['<b>Nights lose money.</b> Contribution is <b>−₹21.52 per night order</b> against +₹97.17 by day: −₹6.3 lakh in 8 weeks, about −₹41 lakh a year if unchanged. Before the ₹2,300 store-night cost, a night order earns money; volume is too low to cover it.',
     '<b>The loss is concentrated.</b> Gurugram and Hyderabad are 84% of it. Their stores take 22–24 orders a night and would need about 45–50 at current pricing. Bengaluru takes 44–46, close to break-even.',
     '<b>Free delivery does not build a lasting habit.</b> Its lift in night orders per user fell from <b>37% in week one to 0% in week eight</b> (95% CI −7% to +7%). It did not bring in significantly more night users, and it cut total contribution by ₹14 per assigned user. Night users did not order more by day.']),
 H('What the change is worth'),
 T([['Scenario (8 weeks)','Contribution'],['As run: half of users free','−₹6.3 lakh'],['Free for all, 4 cities','−₹8.9 lakh'],['₹25 for all, 4 cities','−₹3.7 lakh'],['₹25 for all, Bengaluru + Mumbai only','+₹0.6 lakh'],['Close nights everywhere','₹0']],[300,150]),
 H('Risks and limits'),
 *B(['<b>The kept cities are only break-even.</b> Refunds are not in the contribution definition used here. If refunded GMV is deducted in full, night margin is about ₹13 per order lower and the +₹0.6 lakh becomes a loss. Check what a night refund really costs.',
     'At ₹25 for all, Bengaluru is +₹7.6 per order and Mumbai −₹1.1. Scenarios assume users behave like the control group, orders stay at the same store, and store cost disappears on closure.',
     'Closing two cities may lose some customers; we have no test of that. Track their day orders for four weeks.',
     'Eight weeks of data: longer-term habit or seasonality is not visible.']),
 P('<b>Review in four weeks:</b> contribution per night order by city, orders per store-night, night refund rate, and day orders of former night users.')]
import copy; memo_copy=copy.deepcopy(memo)
doc('CFO_Memo.pdf',memo,46)

# ---- full report ----
a=pd.read_csv(out/'experiment_effects.csv',index_col=0)
def f(x): return f'{x:,.3f}' if abs(x)<2 else f'{x:,.2f}'
exp=[['Metric (since launch)','Control','Free','Difference (95% CI)','p']]+[[i,f(r.control),f(r.free),f'{f(r["diff"])} ({f(r.ci_low)} to {f(r.ci_high)})','&lt;0.001' if r.p<.001 else f'{r.p:.3f}'] for i,r in a.iterrows()]
band=pd.read_csv(out/'margin_by_hour_band.csv'); city=pd.read_csv(out/'margin_by_city_night_day.csv')
def mt(df,keys): return [keys+['Orders','GMV','Net rev.','Rider','Packing','Store','Margin']]+[[*(r[k] for k in keys),f'{int(r.orders):,}',r.gmv,r.net_revenue,r.rider,r.packaging,r.store,r.cm] for _,r in df.iterrows()]
city=city.assign(period=city.is_night.map({True:'Night',False:'Day'}))
story=[P('Zippto Night Owl: are midnight deliveries worth it?','Title'),
 P('<b>Answer:</b> not as run today. A night order loses ₹21.52 after store cost, and the free-delivery lift had disappeared by week eight. The recommendation is in the one-page CFO memo on page 1.'),
 H('1. Data quality'),
 T([['Issue','Rows affected','Fix'],
  ['Duplicate order rows (1,845 app/app, 1,547 app/legacy_pos, 310 legacy/legacy)','3,702','Remove after normalising city and time zone. Matching raw text alone finds only 1,133.'],
  ['City spellings (13 variants, incl. trailing spaces)','102,359 non-standard rows; 13 values before, 4 after','Trim, lower-case, map'],
  ['legacy_pos stamps UTC, app stamps IST','102,224 UTC','Add 5 h 30 min to UTC rows'],
  ['Refunds as negative rows (&lt;order_id&gt;-R)','10,128 raw; 10,005 after cleaning','Join to the original order; use the order\'s time and city. Each refund row is stamped 6 h later, so its own time would shift evening refunds into night.'],
  ['Test orders (C_TEST_QA, ₹1)','917 raw; 900 after de-duplication','Remove'],
  ['Cancelled orders','8,661 after cleaning','Exclude from delivered metrics']],[180,110,205]),Spacer(1,8),
 T([['Step','Rows']]+[[r.step,f'{r.rows:,}'] for r in pd.read_csv(out/'cleaning_log.csv').itertuples()],[300,100]),
 H('2. Unit economics'),
 P('Contribution = 22% × (GMV − discount) + delivery fee − rider cost by IST hour − ₹7 packaging − night store cost. Each night-enabled store-night costs ₹2,300, spread over its orders (all 896 store-nights had orders). Values are ₹ per order. Refunds are not deducted.'),
 T(mt(band,['band']),[78,50,48,50,40,50,45,48]),Spacer(1,8),T(mt(city,['city','period']),[68,40,42,42,46,44,46,42,45]),
 Spacer(1,8),P('<b>Margin per order (Rs) by hour band and city.</b>'),T([['Hour band','Bengaluru','Gurugram','Hyderabad','Mumbai']]+[[r.band,r.Bengaluru,r.Gurugram,r.Hyderabad,r.Mumbai] for r in pd.read_csv(out/'margin_by_band_and_city.csv').itertuples()],[100,90,90,90,90]),
 P('<b>Are night orders margin-positive?</b> No. After night store cost they lose money in all four cities. Before store cost they are positive.'),
 H('3. The 12 questions'),
 T([['#','Answer'],['1','316,981 delivered orders'],['2','Bengaluru ₹32,123,772; Mumbai ₹29,164,027; Gurugram ₹17,017,373; Hyderabad ₹16,815,853'],['3','16.89% night'],['4','Night ₹475.08; day ₹575.30'],['5','On-time: night 80.31%; day 66.58%'],['6','Night −₹21.52; day ₹97.17'],['7','Hyderabad (−₹52.14)'],['8','85.72% (of 8,968 night customers)'],['9','Refund rate: night 2.719%; day 1.810%'],['10','3,702'],['11','102,224'],['12','Control 0.6501; free 0.7467; lift 14.85%']],[35,460]),
 P('Queries: sql/02_questions.sql and outputs/answers.md. Note on Q5: night orders are mostly promised 15 minutes and day orders 10, so night looks better although deliveries take longer (12.5 vs 9.1 minutes).'),
 H('4. Experiment readout'),
 P('Randomisation: 21,098 free vs 20,902 control (sample-ratio test p = 0.34). Pre-launch orders, GMV, margin and city mix are balanced. Signup date differs slightly (p = 0.02; about 3 days on average). Adjusting for signup age, city and pre-launch orders gives the same effect: +0.097 night orders per user (95% CI 0.067 to 0.126).'),
 T(exp,[170,55,55,165,50]),
 P('Night AOV and margin per order are per-order ratios with user-level standard errors. Several metrics are tested; treat marginal p-values with care.'),
 Spacer(1,8),Image(str(rep/'novelty.png'),width=480,height=192),
 P('<b>Novelty effect: yes.</b> The absolute difference shrinks by about 0.0034 night orders per user each week (95% CI 0.0025 to 0.0043; customer-clustered errors). The 8-week average of 14.85% overstates what to expect from now on.'),
 H('5. Dashboard'),P('app.py (Streamlit): orders, GMV, AOV, margin per order, repeat rate and on-time %, filtered by week, city, hour band and experiment group, with drill-down from city to store, day and order.'),
 H('6. Bonus: habit and forecast'),
 P('<b>Day orders.</b> Customers who adopted night ordering did not change their day ordering relative to others (difference-in-differences −0.007 orders per week, 95% CI −0.014 to +0.001). The randomised comparison shows no significant effect of free delivery on day orders (+0.95%, p = 0.28). Night orders look additional rather than moved from the day, but they do not spill into more day orders. The adopter comparison is observational.'),
 P('<b>Repeat.</b> 85.7% of night customers ordered at night again within the 8 weeks, but only about 31–34% did so in the following week.'),
 P('<b>4-week forecast.</b> About 3,580 night orders a week (Bengaluru 1,204; Mumbai 1,118; Gurugram 645; Hyderabad 613), rough range 3,180–3,980. Method: day-of-week pattern × last-21-day level. Error on a 14-day holdout was 2.8% (simple repeat of last week: 3.9%). It assumes current pricing and ignores holidays. Daily values: outputs/night_forecast.csv. An "ask the data" chat was not built.'),
 H('7. AI judgment'),
 P('<b>Where AI helped:</b> an AI assistant (Claude) profiled the files, wrote the SQL, analysis, dashboard and first drafts of this report and the memo.'),
 P('<b>How it was checked:</b> the 12 answers were recomputed in separate pandas code from the raw CSVs (analysis/verify.py) and matched; the dashboard was run with filters applied. Both versions were written by the same AI, so they share its reading of the definitions.'),
 P('<b>Where it was wrong:</b> its first cross-tab of night orders used each row\'s own timestamp, which put refund rows into "night", even before night delivery launched. That impossibility exposed the fixed 6-hour refund offset, and refunds were re-assigned to the original order. Its first exact-duplicate count (1,133) also missed copies that differed only in time zone or city spelling.')]
doc('Zippto_Night_Owl_Report.pdf',memo_copy+[PageBreak()]+story,46)
