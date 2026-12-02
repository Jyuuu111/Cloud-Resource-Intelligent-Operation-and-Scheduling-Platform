"""Small process-local cache for immutable display aggregates, with single-flight."""
import copy,json,threading,time
from collections import OrderedDict

class SummaryCache:
    def __init__(self,capacity=128,ttl=10,max_bytes=16*1024**2,max_item_bytes=2*1024**2):
        self.capacity=capacity;self.ttl=ttl;self.max_bytes=max_bytes;self.max_item_bytes=max_item_bytes;self.bytes=0;self.values=OrderedDict();self.pending={};self.lock=threading.Lock()
    def get(self,key,build):
        while True:
            with self.lock:
                found=self.values.get(key)
                if found and found[0]>time.monotonic():
                    self.values.move_to_end(key);return copy.deepcopy(found[1])
                if found:self.bytes-=self.values.pop(key)[2]
                event=self.pending.get(key)
                if event is None:event=threading.Event();self.pending[key]=event;owner=True
                else:owner=False
            if owner:break
            # Recheck after the owner succeeds or fails; do not cache failures.
            if not event.wait(30):raise TimeoutError('Summary calculation is still running')
        try:
            value=build()
            weight=len(value) if isinstance(value,bytes) else len(json.dumps(value,ensure_ascii=False).encode('utf-8'))
            with self.lock:
                if weight<=min(self.max_item_bytes,self.max_bytes):
                    self.values[key]=(time.monotonic()+self.ttl,copy.deepcopy(value),weight);self.bytes+=weight;self.values.move_to_end(key)
                    while len(self.values)>self.capacity or self.bytes>self.max_bytes:self.bytes-=self.values.popitem(last=False)[1][2]
            return value
        finally:
            with self.lock:self.pending.pop(key,None);event.set()

summaries=SummaryCache()
