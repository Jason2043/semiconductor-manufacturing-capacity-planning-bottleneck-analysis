import sqlite3
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from simulation import simulate
from ingest import minutes

class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        for filename in ['01_schema.sql','02_capacity.sql','03_kpis.sql']:
            self.db.executescript((ROOT/'sql'/filename).read_text())
        self.db.execute("INSERT INTO tool_group VALUES('test','G','area',1,0,0,1)")
        self.db.execute("INSERT INTO route_step VALUES('test','R',1,'G','Lot',10,0,0,0,1,0,1)")
        self.db.execute("INSERT INTO release_stream VALUES('test','S','R',10,25,0,100,1,'HVM')")

    def tearDown(self):
        self.db.close()

    def test_known_cycle_time_and_flow_conservation(self):
        simulate(self.db,'test','base',1,1,0)
        rows=self.db.execute('SELECT * FROM lot_result').fetchall()
        self.assertEqual(len(rows),15)
        self.assertTrue(all(abs(r['completion_min']-r['release_min']-17.5)<1e-8 for r in rows))
        busy=self.db.execute('SELECT busy_min FROM resource_result').fetchone()[0]
        self.assertEqual(busy,150)

    def test_reentrant_visit_and_censoring(self):
        self.db.execute("INSERT INTO route_step VALUES('test','R',2,'G','Lot',10,0,0,0,1,0,1)")
        simulate(self.db,'test','base',1,.015,0)
        row=self.db.execute('SELECT * FROM lot_result').fetchone()
        self.assertIsNone(row['completion_min'])
        # First visit 7.5..17.5; second arrival is beyond horizon 21.6.
        self.assertAlmostEqual(self.db.execute('SELECT busy_min FROM resource_result').fetchone()[0],10)

    def test_warmup_busy_clipping(self):
        simulate(self.db,'test','base',1,1,10/1440)
        self.assertAlmostEqual(self.db.execute('SELECT busy_min FROM resource_result').fetchone()[0],147.5)

    def test_sampling_skips_step(self):
        self.db.execute('UPDATE route_step SET sampling=0')
        simulate(self.db,'test','base',1,1,0)
        self.assertTrue(all(r[0]==r[1] for r in self.db.execute('SELECT release_min,completion_min FROM lot_result')))
        self.assertEqual(self.db.execute('SELECT busy_min FROM resource_result').fetchone()[0],0)

    def test_overload_occupancy_bound_and_wip(self):
        self.db.execute('UPDATE release_stream SET interval_min=1')
        simulate(self.db,'test','base',1,1,0)
        self.assertLessEqual(self.db.execute('SELECT effective_occupancy FROM v_equipment_kpis').fetchone()[0],1)
        unfinished=self.db.execute('SELECT COUNT(*) FROM lot_result WHERE completion_min IS NULL').fetchone()[0]
        snapshot=self.db.execute('SELECT SUM(lots) FROM wip_snapshot').fetchone()[0]
        self.assertEqual(unfinished,snapshot)

    def test_td_reserved_and_shared_conserve_releases(self):
        self.db.execute('UPDATE tool_group SET tools=2')
        self.db.execute("INSERT INTO route_step VALUES('test','Route_Product_E1',1,'G','Lot',10,0,0,0,1,0,1)")
        self.db.execute("INSERT INTO engineering_release VALUES('test','E1','Route_Product_E1',20,5,0)")
        for name,reserved in [('shared',False),('reserved',True)]:
            simulate(self.db,'test',name,1,1,0,dedicated=reserved)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM lot_result').fetchone()[0],32)
        self.assertTrue(all(r[0]<=1 for r in self.db.execute('SELECT effective_occupancy FROM v_equipment_kpis')))

    def test_capacity_units(self):
        self.assertEqual(minutes(1,'day'),1440)
        self.assertEqual(minutes(2,'hr'),120)
        demand=self.db.execute('SELECT demand_min_day FROM v_capacity').fetchone()[0]
        self.assertEqual(demand,144)
        with self.assertRaises(ValueError):
            minutes(1,'unknown')

    def test_snapshot_includes_completion_at_endpoint(self):
        self.db.execute('UPDATE route_step SET mean_min=1432.5')
        self.db.execute('UPDATE release_stream SET interval_min=2000')
        simulate(self.db,'test','base',1,1,0)
        self.assertEqual(self.db.execute('SELECT SUM(lots) FROM wip_snapshot').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT completion_min FROM lot_result').fetchone()[0],1440)

if __name__=='__main__':
    unittest.main()
