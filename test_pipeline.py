import unittest,tempfile,os,json
from pathlib import Path
import duckdb,pandas as pd
from pipeline import demo,ingest,metrics,report
from streamlit.testing.v1 import AppTest
class Tests(unittest.TestCase):
 def test_raw_and_mart(self):
  with duckdb.connect('output/warehouse.duckdb',read_only=True) as c:
   self.assertEqual(c.execute('select count(*) from raw.orders').fetchone()[0],800)
   self.assertEqual(c.execute('select count(*) from main.fct_orders').fetchone()[0],800)
   a=c.execute('select sum(price) from main.fct_items').fetchone()[0]
   self.assertAlmostEqual(float(a),metrics(c)['gmv'],places=2)
   self.assertEqual(metrics(c,' and o.state=?',['nonexistent'])['orders'],0)
 def test_report(self):
  r=json.loads(Path('output/report.json').read_text());self.assertAlmostEqual(sum(x['gmv'] for x in r['monthly']),r['kpi']['gmv'],places=2)
  self.assertAlmostEqual(sum(x['gmv'] for x in r['category']),r['kpi']['gmv'],places=2)
 def test_ui(self):
  a=AppTest.from_file('app.py',default_timeout=30).run();self.assertFalse(a.exception,a.exception);self.assertEqual(len(a.metric),5)
  a.selectbox[0].select('SP').run();self.assertFalse(a.exception,a.exception);self.assertNotEqual(a.metric[0].value,'800')
  a.selectbox[2].select('home').run();self.assertFalse(a.exception,a.exception)
