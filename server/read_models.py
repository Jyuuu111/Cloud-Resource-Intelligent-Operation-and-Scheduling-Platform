"""Persisted display aggregates, built during initialization, never per GET."""
import math,time

def prepare(c,rebuild=False):
    c.execute('CREATE INDEX IF NOT EXISTS services_cluster_cursor ON services(cluster_id,id)')
    c.execute('CREATE INDEX IF NOT EXISTS orders_service_scope ON work_orders(service_id,worker_id,cluster_id)')
    c.execute('CREATE INDEX IF NOT EXISTS orders_cluster_cursor ON work_orders(cluster_id,id)')
    c.execute('CREATE TABLE IF NOT EXISTS read_model_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS service_daily_features(service_id TEXT NOT NULL,day TEXT NOT NULL,cv REAL NOT NULL,PRIMARY KEY(service_id,day))')
    if rebuild or not c.execute("SELECT 1 FROM read_model_meta WHERE key='daily_features_v1'").fetchone():
        rows=c.execute('SELECT service_id,substr(time,1,10),AVG(requested_cpu),AVG(requested_cpu*requested_cpu) FROM service_samples GROUP BY service_id,substr(time,1,10)').fetchall()
        c.execute('DELETE FROM service_daily_features')
        c.executemany('INSERT INTO service_daily_features VALUES (?,?,?)',[(ident,day,round(math.sqrt(max(0,square-avg*avg))/avg*100,3) if avg>0 else 0) for ident,day,avg,square in rows])
        c.execute("INSERT OR REPLACE INTO read_model_meta VALUES ('daily_features_v1',?)",(str(time.time_ns()),))
    c.commit()
