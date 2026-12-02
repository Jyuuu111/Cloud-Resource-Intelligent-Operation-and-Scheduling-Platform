import concurrent.futures,threading,unittest
from unittest.mock import patch
from summary_cache import SummaryCache

class SummaryCacheTests(unittest.TestCase):
 def test_single_flight_and_copy_isolation(self):
  cache=SummaryCache();entered=threading.Event();release=threading.Event();calls=[]
  def build():calls.append(1);entered.set();release.wait(3);return {'values':[1]}
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
   first=pool.submit(cache.get,'scope-a',build);self.assertTrue(entered.wait(3));others=[pool.submit(cache.get,'scope-a',build) for _ in range(7)];release.set();results=[first.result()]+[f.result() for f in others]
  self.assertEqual(1,len(calls));results[0]['values'].append(2);self.assertEqual([1],cache.get('scope-a',build)['values'])
 def test_expiry_capacity_scope_and_failures(self):
  cache=SummaryCache(capacity=2,ttl=10)
  with patch('summary_cache.time.monotonic',return_value=0):
   self.assertEqual(1,cache.get('a',lambda:1));self.assertEqual(2,cache.get('b',lambda:2));self.assertEqual(3,cache.get('c',lambda:3));self.assertNotIn('a',cache.values)
  with patch('summary_cache.time.monotonic',return_value=11):self.assertEqual(4,cache.get('c',lambda:4))
  def bad():raise ValueError('not cached')
  self.assertRaises(ValueError,cache.get,'failure',bad);self.assertEqual(5,cache.get('failure',lambda:5));self.assertFalse(cache.pending)
 def test_payload_budget_and_oversized_bypass(self):
  cache=SummaryCache(max_bytes=10,max_item_bytes=8)
  cache.get('a',lambda:b'123456');cache.get('b',lambda:b'123456');self.assertNotIn('a',cache.values);self.assertEqual(6,cache.bytes)
  self.assertEqual(b'123456789',cache.get('large',lambda:b'123456789'));self.assertNotIn('large',cache.values);self.assertLessEqual(cache.bytes,10)

if __name__=='__main__':unittest.main()
