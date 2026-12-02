"""Resource-specific contracts, separate from workflow integration tests."""
import unittest
from simulation.forecasting import compare,imbalance,metrics,prediction,date

class ResourceSemanticsTests(unittest.TestCase):
 def test_heterogeneous_nodes_normalize_before_balance(self):
  from datetime import datetime
  equal_utilization=[[10,20,40]]
  result=compare(equal_utilization,equal_utilization,[20,40,80],[datetime(2025,1,1)])
  self.assertEqual([50,50,50],result['afterRates'])
  self.assertEqual(0,result['afterU'])
  self.assertGreater(imbalance(equal_utilization[0]),0)

 def test_candidate_penalizes_capacity_and_reports_normalized_skew(self):
  from datetime import datetime
  result=compare([[5,10,20]],[[25,10,20]],[20,40,80],[datetime(2025,1,1)])
  self.assertEqual(125,result['maxRate'])
  self.assertEqual(80,result['afterU'])

 def test_baseline_never_reads_after_forecast_origin(self):
  origin=date('2025-01-18 23:00:00');target=date('2025-01-20 00:00:00')
  data={date('2025-01-19 00:00:00'):{'load':[999,999,999]},date('2025-01-18 00:00:00'):{'load':[1,2,3]}}
  self.assertEqual([1,2,3],prediction(data,target,origin,'previous_day','load'))

 def test_zero_actual_values_are_excluded_from_mape_only(self):
  result=metrics([0,10],[3,12])
  self.assertEqual(2,result['samples']);self.assertEqual(1,result['mapeSamples']);self.assertEqual(20,result['mape'])
