"""Small TTL/LRU cache for immutable pure computation results."""
from collections import OrderedDict
from threading import RLock
from time import monotonic
from math import isfinite

class FeatureCache:
    def __init__(self, capacity=1024, ttl=300, clock=monotonic):
        if type(capacity) is not int or not 1<=capacity<=4096:
            raise ValueError("Capacity must be 1-4096")
        if type(ttl) not in (int,float) or not isfinite(ttl) or not 0<ttl<=3600:
            raise ValueError("TTL must be positive and at most 3600 seconds")
        self.capacity=capacity
        self.ttl=ttl
        self.clock=clock
        self._entries=OrderedDict()
        self._lock=RLock()
        self.clear()

    def clear(self):
        with self._lock:
            self._entries.clear()
            self._hits=self._misses=self._evictions=self._expired=self._bypasses=0

    def _prune(self, now):
        # The maximum is bounded; expired entries are never returned.
        expired=[key for key,(_,expiry) in self._entries.items() if expiry<=now]
        for key in expired:
            del self._entries[key]
        self._expired+=len(expired)

    def get(self,key,compute,enabled=True):
        # Only small tuples of short, exact strings are retained. No opaque
        # dictionaries, user profiles, request bodies or model responses.
        bounded=(type(key) is tuple and 1<=len(key)<=3 and
                 all(type(s) is str and len(s)<=160 for s in key))
        if not enabled or not bounded:
            with self._lock:
                self._bypasses+=1
            return compute()
        with self._lock:
            now=self.clock()
            entry=self._entries.get(key)
            if entry is not None:
                value,expiry=entry
                if expiry>now:
                    self._hits+=1
                    self._entries.move_to_end(key)
                    return value
                del self._entries[key]
                self._expired+=1
            self._misses+=1
            value=compute()  # Small pure calculation, single fill for a key.
            self._prune(self.clock())
            self._entries[key]=(value,self.clock()+self.ttl)
            if len(self._entries)>self.capacity:
                self._entries.popitem(last=False)
                self._evictions+=1
            return value

    def stats(self):
        with self._lock:
            self._prune(self.clock())
            return dict(entries=len(self._entries),capacity=self.capacity,
                        hits=self._hits,misses=self._misses,evictions=self._evictions,
                        expired=self._expired,bypasses=self._bypasses)
