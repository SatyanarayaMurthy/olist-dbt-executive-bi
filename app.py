import streamlit as st, pandas as pd, json, duckdb
from pathlib import Path
st.set_page_config(page_title='Commerce intelligence',layout='wide')
st.title('Commerce intelligence')
st.caption('Delivered-order GMV • delivery reliability • repeat purchasing')
base=Path('output/report.json')
if not base.exists():base=Path('reports/report.json')
if not base.exists():st.error('Run python pipeline.py first.');st.stop()
r=json.loads(base.read_text());st.info(r['source'])
db=Path('output/warehouse.duckdb')
if db.exists():
 from pipeline import metrics
 with duckdb.connect(str(db),read_only=True) as con:
  opts=con.execute("select distinct state from main.fct_orders order by 1").fetchdf().state.tolist()
  months=con.execute("select distinct strftime(purchase_ts,'%Y-%m') m from main.fct_orders order by 1").fetchdf().m.tolist()
  cats=con.execute("select distinct category from main.dim_products order by 1").fetchdf().category.tolist()
  state=st.selectbox('State',['All']+opts);month=st.selectbox('Month',['All']+months);category=st.selectbox('Category (order scope)',['All']+cats)
  clauses=[];params=[]
  if state!='All':clauses.append('o.state=?');params.append(state)
  if month!='All':clauses.append("strftime(o.purchase_ts,'%Y-%m')=?");params.append(month)
  if category!='All':clauses.append('exists(select 1 from main.fct_items i join main.dim_products p on i.product_id=p.product_id where i.order_id=o.order_id and p.category=?)');params.append(category)
  filt=' and '+' and '.join(clauses) if clauses else ''
  k=metrics(con,filt,params)
 st.caption('Selected orders: GMV includes all lines in those orders. Historical charts below retain the full dataset.')
else:k=r['kpi'];st.caption('Static aggregate snapshot. Run pipeline.py to enable live filters.')
def fmt(v,kind):
 if pd.isna(v):return '—'
 return f'{v:,.0f}' if kind=='count' else f'{v:,.2f}' if kind=='number' else f'{v:.1%}'
for col,(title,key,kind) in zip(st.columns(5),[('Delivered orders','orders','count'),('Item GMV (BRL)','gmv','number'),('Delivery days','delivery_days','number'),('Late delivery','late_rate','percent'),('Repeat buyers','repeat_rate','percent')]):
 col.metric(title,fmt(k[key],kind))
a,b,c=st.tabs(['Trend','Delivery','Categories'])
with a:
 t=pd.DataFrame(r['monthly']);st.line_chart(t.set_index('month')['gmv']);st.dataframe(t,width='stretch')
with b:
 t=pd.DataFrame(r['state']);st.bar_chart(t.set_index('state')['late_rate']);st.dataframe(t,width='stretch')
with c:
 t=pd.DataFrame(r['category']).sort_values('gmv',ascending=False);st.bar_chart(t.head(15).set_index('category')['gmv']);st.dataframe(t,width='stretch')
st.download_button('Export report JSON',json.dumps(r,indent=2),'commerce-report.json')
