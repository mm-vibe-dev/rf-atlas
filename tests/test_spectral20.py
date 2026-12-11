import threading,unittest
import numpy as np
from scipy.signal import welch
from rfatlas.spectral import welch_complex


class SpectrumTests(unittest.TestCase):
    def test_batched_density_matches_independent_scipy_reference(self):
        rng=np.random.default_rng(2020)
        for n in (4096,10001,1_000_000):
            x=.3*(rng.normal(size=n)+1j*rng.normal(size=n))+1.2
            f,p=welch_complex(x,250000)
            expected_f,expected=welch(x,fs=250000,nperseg=2048,return_onesided=False)
            np.testing.assert_array_equal(f,expected_f)
            np.testing.assert_allclose(p,expected,rtol=2e-12,atol=1e-20)

    def test_cancel_and_unsupported_input(self):
        event=threading.Event();event.set()
        with self.assertRaises(InterruptedError):welch_complex(np.ones(4096,complex),48000,cancel_event=event)
        for x in (np.ones(4096),np.ones(1_000_001,complex),np.full(4096,complex(float('nan')))):
            with self.assertRaises(ValueError):welch_complex(x,48000)
