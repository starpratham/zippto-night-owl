"""Build the cleaned data and the answers.  Run from repo root:  python analysis/build.py"""
import json, pathlib, duckdb, pandas as pd
root = pathlib.Path(__file__).resolve().parents[1]
raw = root/'data'/'raw'
con = duckdb.connect()
for name, f in [('raw','orders.csv'),('stores','stores.csv'),('experiment','experiment_assignment.csv'),('rider_cost','cost_rider_by_hour.csv')]:
    con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv('{raw/f}', header=true, all_varchar=true, nullstr='__NULL__')")
cs = json.loads((raw/'cost_sheet.json').read_text()); cs.pop('notes')
con.register('costs_df', pd.DataFrame([cs])); con.execute("CREATE TABLE costs AS SELECT * FROM costs_df")
con.execute((root/'sql'/'01_clean.sql').read_text())

def count(q): return con.execute(q).fetchone()[0]
log = pd.DataFrame([
 ('Raw rows', count("select count(*) from raw")),
 ('After removing duplicates', count("select count(*) from dedup")),
 ('After removing test orders', count("select count(*) from clean_rows")),
 ('of which DELIVERED', count("select count(*) from clean_rows where status='DELIVERED'")),
 ('of which REFUNDED (negative rows)', count("select count(*) from clean_rows where status='REFUNDED'")),
 ('of which CANCELLED', count("select count(*) from clean_rows where status='CANCELLED'")),
], columns=['step','rows'])
log.to_csv(root/'outputs'/'cleaning_log.csv', index=False)

answers = []
blocks = (root/'sql'/'02_questions.sql').read_text().split('-- Q')[1:]
for b in blocks:
    head, q = b.split('\n',1)
    df = con.execute(q).df()
    answers.append(('Q'+head, df, q.strip()))
with open(root/'outputs'/'answers.md','w') as f:
    f.write('# Answer table\n\n')
    for h, df, q in answers:
        f.write(f"## {h}\n\n{df.to_markdown(index=False, floatfmt=',.4f')}\n\n```sql\n{q}\n```\n\n")
        print(h); print(df.to_string(index=False))

cols = ['order_id','customer_id','store_id','city','ts_ist','order_date','week','hr','is_night','since_launch','gmv','discount','delivery_fee','promo_code',
        'refunded_gmv','promised_minutes','delivered_minutes','on_time','experiment_group','net_revenue','rider_cost','packaging_cost','store_cost','contribution']
con.execute(f"COPY (SELECT {','.join(cols)} FROM orders ORDER BY ts_ist, order_id) TO '{root/'data'/'orders_clean.parquet'}' (FORMAT parquet, COMPRESSION zstd)")
con.execute(f"COPY experiment TO '{root/'data'/'experiment.parquet'}' (FORMAT parquet)")
print(log.to_string(index=False))
