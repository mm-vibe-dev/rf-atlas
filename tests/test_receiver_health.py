"""Delivery evidence must survive stale rows, failed starts and cleanup races."""
import unittest
from rfatlas.receiver_health import ReceiverHealth


class HealthTests(unittest.TestCase):
    def test_process_creation_is_not_delivery_and_stale_delivery_is_not_health(self):
        now=[10.]; h=ReceiverHealth(timeout=1,clock=lambda:now[0])
        h.opening(); h.opened()
        self.assertFalse(h.snapshot()['sample_delivery_verified'])
        h.delivery(50000,250000,4)
        self.assertTrue(h.snapshot()['sample_delivery_verified'])
        self.assertEqual(h.snapshot()['sample_duration_s'],.1)
        now[0]+=1.01
        self.assertEqual(h.snapshot()['state'],'STALLED')
        self.assertFalse(h.snapshot()['sample_delivery_verified'])
        self.assertEqual(h.snapshot()['stalls'],1)
        self.assertEqual(h.snapshot()['maximum_queue_blocks'],4)

    def test_restart_requires_cleanup_and_new_delivery(self):
        h=ReceiverHealth();h.opened();h.failed(timeout=True)
        with self.assertRaises(RuntimeError):h.recovery_delay()
        h.cleanup();self.assertEqual(h.recovery_delay(),.5)
        h.opening();h.opened()
        self.assertEqual(h.snapshot()['verified_recoveries'],0)
        h.delivery(8192,250000)
        self.assertEqual(h.snapshot()['verified_recoveries'],1)
        h.failed(timeout=True);h.cleanup()
        self.assertIsNone(h.recovery_delay())
        self.assertEqual(h.snapshot()['state'],'ERROR')

    def test_late_reader_cannot_restore_health_after_stop(self):
        h=ReceiverHealth();h.opened();h.delivery(8192,250000);h.stop()
        with self.assertRaises(RuntimeError):h.delivery(8192,250000)
        self.assertFalse(h.snapshot()['sample_delivery_verified'])

    def test_spectrum_delivery_does_not_invent_iq_bytes(self):
        h=ReceiverHealth();h.opened();h.delivery(4096,None,kind='SPECTRUM')
        s=h.snapshot();self.assertTrue(s['sample_delivery_verified'])
        self.assertEqual(s['received_iq_bytes'],0)
        self.assertEqual(s['sample_duration_s'],0)

    def test_invalid_policy_and_partial_cu8_rejected(self):
        for timeout in (True,float('nan'),float('inf'),0,61):
            with self.assertRaises(ValueError):ReceiverHealth(timeout=timeout)
        h=ReceiverHealth();h.opened()
        for size,rate in ((1,250000),(8192,True),(8192,float('nan')),(0,250000)):
            with self.assertRaises(ValueError):h.delivery(size,rate)
