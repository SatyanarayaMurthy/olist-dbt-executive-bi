"""Immutable raw loads, dbt build and an independently reconciled report."""
import argparse,os,subprocess,json,sys
from pathlib import Path
import pandas as pd,numpy as np,duckdb
ROOT=Path(__file__).resolve().parent
COLS={'orders':['order_id','customer_id','order_status','order_purchase_timestamp','order_delivered_customer_date','order_estimated_delivery_date'],'customers':['customer_id','customer_unique_id','customer_state'],'items':['order_id','order_item_id','product_id','price','freight_value'],'products':['product_id','product_category_name']}
FILES={'orders':'orders','customers':'customers','items':'order_items','products':'products'}
def demo():
 rng=np.random.default_rng(23);N=800
 dates=pd.Timestamp('2024-01-01')+pd.to_timedelta(np.arange(N)//4,unit='D')
 orders=pd.DataFrame({'order_id':[f'O{i}' for i in range(N)],'customer_id':[f'C{i}' for i in range(N)],'order_status':'delivered','order_purchase_timestamp':dates,'order_delivered_customer_date':dates+pd.to_timedelta(rng.integers(2,12,N),unit='D'),'order_estimated_delivery_date':dates+pd.Timedelta(days=8)})
 customers=pd.DataFrame({'customer_id':orders.customer_id,'customer_unique_id':[f'B{i%540}' for i in range(N)],'customer_state':rng.choice(['SP','RJ','MG','PR'],N)})
 products=pd.DataFrame({'product_id':[f'P{i}' for i in range(12)],'product_category_name':['home','fashion','electronics']*4})
 ix=np.repeat(np.arange(N),rng.integers(1,4,N));items=pd.DataFrame({'order_id':orders.order_id.iloc[ix].to_numpy(),'product_id':rng.choice(products.product_id,len(ix)),'price':rng.uniform(10,200,len(ix)).round(2),'freight_value':rng.uniform(2,20,len(ix)).round(2)})
 items['order_item_id']=items.groupby('order_id').cumcount()+1
 return dict(orders=orders,customers=customers,items=items,products=products)
def load(path):
 return {k:pd.read_csv(Path(path)/f'olist_{name}_dataset.csv',usecols=COLS[k]) for k,name in FILES.items()}
def ingest(data,path,target):
 if target=='local':
  con=duckdb.connect(str(path));con.execute('CREATE SCHEMA IF NOT EXISTS raw')
  for k,df in data.items():
   con.register('incoming',df[COLS[k]]);con.execute(f'CREATE OR REPLACE TABLE raw.{k} AS SELECT * FROM incoming');con.unregister('incoming')
  con.close()
 else:
  import psycopg2
  from psycopg2.extras import execute_values
  with psycopg2.connect(host=os.getenv('PGHOST','localhost'),port=os.getenv('PGPORT','5432'),user=os.getenv('PGUSER','postgres'),password=os.getenv('PGPASSWORD',''),dbname=os.getenv('PGDATABASE','olist')) as con:
   with con.cursor() as cur:
    cur.execute('CREATE SCHEMA IF NOT EXISTS raw')
    for k,df in data.items():
     frame=df[COLS[k]].copy();cur.execute(f'DROP TABLE IF EXISTS raw.{k}')
     types=['DOUBLE PRECISION' if pd.api.types.is_numeric_dtype(frame[c]) else 'TEXT' for c in frame]
     cur.execute(f'CREATE TABLE raw.{k} ('+','.join(f'"{c}" {t}' for c,t in zip(frame,types))+')')
     values=frame.astype(object).where(frame.notna(),None).itertuples(index=False,name=None)
     execute_values(cur,f'INSERT INTO raw.{k} VALUES %s',list(values),page_size=1000)
def metrics(con,where="",params=None):
 sql="""with chosen as (select o.* from main.fct_orders o where order_status='delivered' """+where+"""),
 buyers as (select customer_unique_id,count(*) n from chosen group by 1)
 select count(*) orders, coalesce(sum(item_gmv),0) gmv,
 avg(delivery_days) delivery_days, avg(late) late_rate,
 (select avg(case when n>=2 then 1.0 else 0.0 end) from buyers) repeat_rate from chosen"""
 return con.execute(sql,params or []).fetchdf().iloc[0].to_dict()
def report(path,target,source,out):
 if target=='postgres':
  import psycopg2
  con=psycopg2.connect(host=os.getenv('PGHOST','localhost'),port=os.getenv('PGPORT','5432'),user=os.getenv('PGUSER','postgres'),password=os.getenv('PGPASSWORD',''),dbname=os.getenv('PGDATABASE','olist'))
  q=lambda sql:pd.read_sql(sql.replace('main.','analytics.'),con)
 else:
  con=duckdb.connect(str(path),read_only=True);q=lambda sql:con.execute(sql).fetchdf()
 f=q('select * from main.fct_orders');items=q('select * from main.fct_items');products=q('select * from main.dim_products');con.close()
 f=f[f.order_status=='delivered'].copy();f['month']=pd.to_datetime(f.purchase_ts).dt.to_period('M').astype(str)
 f['repeat']=f.groupby('customer_unique_id').order_id.transform('count')>=2
 item=items.merge(products,on='product_id',validate='many_to_one').merge(f[['order_id','customer_unique_id','repeat','month','state']],on='order_id',validate='many_to_one')
 assert np.isclose(f.item_gmv.sum(),item.price.sum(),atol=.01)
 # Portable snapshot of aggregate slice; raw identifiers stay local.
 month=f.groupby('month').agg(gmv=('item_gmv','sum'),orders=('order_id','size')).reset_index()
 state=f.groupby('state').agg(orders=('order_id','size'),late_rate=('late','mean'),delivery_days=('delivery_days','mean')).reset_index()
 cat=item.groupby('category').agg(gmv=('price','sum'),orders=('order_id','nunique'),buyers=('customer_unique_id','nunique')).reset_index()
 repeat=item[item.repeat].groupby('category').customer_unique_id.nunique();cat['repeat_buyers']=cat.category.map(repeat).fillna(0).astype(int)
 kpi={'orders':int(len(f)),'gmv':round(float(f.item_gmv.sum()),2),'delivery_days':float(f.delivery_days.mean()),'late_rate':float(f.late.mean()),'repeat_rate':float(f.drop_duplicates('customer_unique_id').repeat.mean())}
 result={'source':source,'kpi':kpi,'monthly':month.to_dict('records'),'state':state.to_dict('records'),'category':cat.to_dict('records')}
 out.mkdir(parents=True,exist_ok=True)
 (out/'report.json').write_text(json.dumps(result,indent=2,default=str,allow_nan=False))
 for n,t in [('monthly',month),('state',state),('category',cat)]:t.to_csv(out/f'{n}.csv',index=False)
 return result
def main():
 p=argparse.ArgumentParser();p.add_argument('--input-dir');p.add_argument('--output',type=Path,default=Path('output'));p.add_argument('--target',choices=['local','postgres'],default='local');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 path=(a.output/'warehouse.duckdb').resolve();data=load(a.input_dir) if a.input_dir else demo()
 ingest(data,path,a.target)
 env=dict(os.environ,WAREHOUSE_PATH=str(path))
 subprocess.run(['dbt','build','--project-dir',str(ROOT),'--profiles-dir',str(ROOT),'--target',a.target],env=env,check=True)
 result=report(path,a.target,'Olist historical CSVs' if a.input_dir else 'Synthetic demonstration',a.output)
 print(json.dumps(result['kpi'],indent=2))
if __name__=='__main__':main()
