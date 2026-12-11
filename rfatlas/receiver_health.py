"""Bounded delivery evidence, separate from enumeration and process creation.

CU8 has no hardware clock. Sample duration is derived from delivered bytes and
nominal rate; host delivery spans and gaps are reported separately.
"""
from collections import deque
import math
import threading
import time


class ReceiverHealth:
    def __init__(self, timeout=5., recovery_budget=1, clock=time.monotonic):
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or not 0 < timeout <= 60 or type(recovery_budget) is not int or not 0 <= recovery_budget <= 3:
            raise ValueError('Invalid bounded receiver health policy')
        self.timeout=timeout; self.budget=recovery_budget; self.clock=clock
        self.lock=threading.RLock(); self.reset()

    def reset(self):
        with self.lock:
            self.state='IDLE'; self.bytes=0; self.samples_s=0.; self.last=None
            self.first=None; self.last_utc=None; self.opened_at=None; self.owner=False
            self.process_alive=False; self.failures=0; self.timeouts=0
            self.recoveries=0; self.recovered=0; self.stalls=0; self.queue=0
            self.max_queue=0; self.kind=None; self.rate=None; self.reason=None
            self.history=deque(maxlen=32); self.pending_recovery=False

    def _state(self, value):
        if self.state!=value:self.history.append(dict(state=value,at_monotonic=self.clock()))
        self.state=value

    def opening(self):
        with self.lock:self.opened_at=self.clock();self._state('OPENING')

    def opened(self):
        with self.lock:
            self.owner=True;self.process_alive=True;self.opened_at=self.clock()
            self._state('OPENED_UNVERIFIED')

    def delivery(self, byte_count, rate, queue_depth=0, *, kind='CU8'):
        if type(byte_count) is not int or byte_count<=0 or kind not in ('CU8','SPECTRUM'):
            raise ValueError('Actual positive bounded delivery required')
        if type(queue_depth) is not int or not 0<=queue_depth<=1024:raise ValueError('Invalid queue pressure')
        if kind=='CU8' and (byte_count%2 or type(rate) not in (int,float) or not math.isfinite(rate) or rate<=0):
            raise ValueError('Valid CU8 byte count and nominal rate required')
        with self.lock:
            if not self.owner or (kind=='CU8' and not self.process_alive):
                raise RuntimeError('Delivery requires an owned running acquisition')
            now=self.clock();self.last=now;self.first=now if self.first is None else self.first
            self.last_utc=time.time();self.queue=queue_depth;self.max_queue=max(self.max_queue,queue_depth)
            self.bytes+=byte_count if kind=='CU8' else 0
            self.samples_s+=byte_count/(2*rate) if kind=='CU8' else 0
            self.kind=kind;self.rate=rate;self.failures=0;self.reason=None
            if self.pending_recovery:self.recovered+=1;self.pending_recovery=False
            self._state('RECEIVING')

    def failed(self, *, timeout=False):
        with self.lock:
            self.failures+=1;self.timeouts+=int(timeout);self.reason='DELIVERY_TIMEOUT' if timeout else 'ACQUISITION_FAILED'
            if timeout and self.state!='STALLED':self.stalls+=1
            self._state('STALLED' if timeout else 'ERROR')

    def cleanup(self):
        with self.lock:self.owner=False;self.process_alive=False

    def process_exited(self):
        """Finite child ended; session may still hold ownership."""
        with self.lock:self.process_alive=False

    def recovery_delay(self):
        with self.lock:
            if self.owner or self.process_alive:raise RuntimeError('Recovery requires confirmed owned-process cleanup')
            if self.recoveries>=self.budget:self._state('ERROR');return None
            self.recoveries+=1;self.pending_recovery=True;self._state('RECOVERING')
            return min(4.,.5*2**(self.recoveries-1))

    def stop(self, preserve_error=False):
        with self.lock:
            self.owner=False;self.process_alive=False;self.pending_recovery=False
            self._state('ERROR' if preserve_error else 'IDLE')

    def snapshot(self):
        with self.lock:
            now=self.clock();age=None if self.last is None else max(0.,now-self.last)
            if self.state=='RECEIVING' and age>self.timeout:
                self.stalls+=1;self.reason='DELIVERY_STALE';self._state('STALLED')
            fresh=self.state=='RECEIVING' and self.owner and (self.process_alive or self.kind=='SPECTRUM') and age is not None and age<=self.timeout
            return dict(state=self.state,sample_delivery_verified=bool(fresh),evidence_kind=self.kind,
                received_iq_bytes=self.bytes,nominal_sample_rate_hz=self.rate,
                sample_duration_s=self.samples_s,host_delivery_span_s=0. if self.first is None else self.last-self.first,
                last_sample_utc=self.last_utc,delivery_age_s=age,read_failures=self.failures,
                read_timeouts=self.timeouts,stalls=self.stalls,recovery_attempts=self.recoveries,
                verified_recoveries=self.recovered,recovery_budget=self.budget,
                owner_held=self.owner,process_alive=self.process_alive,queue_blocks=self.queue,
                maximum_queue_blocks=self.max_queue,reason=self.reason,history=list(self.history),
                timing_basis='Nominal-rate CU8 duration and host delivery timing; no hardware timestamps')
