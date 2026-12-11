"""Bounded batched complex Welch PSD with scipy-compatible default semantics."""
import numpy as np
from scipy.signal.windows import hann


def welch_complex(iq,rate,nperseg=2048,*,cancel_event=None):
    """Periodic Hann, half overlap, constant detrend, two-sided density.

    At most 64 windows are copied per FFT batch. This avoids per-window Python
    dispatch and unbounded materialization of all overlapping windows.
    """
    x=np.asarray(iq)
    if x.ndim!=1 or not np.iscomplexobj(x) or not 16<=len(x)<=1_000_000 or not np.isfinite(x).all():raise ValueError('Bounded finite complex spectrum required')
    if type(rate) not in (int,float) or not np.isfinite(rate) or rate<=0 or type(nperseg) is not int or not 16<=nperseg<=8192:raise ValueError('Invalid spectrum policy')
    n=min(nperseg,len(x));hop=n-n//2;window=hann(n,sym=False)
    frames=np.lib.stride_tricks.sliding_window_view(x,n)[::hop]
    power=np.zeros(n,float)
    for start in range(0,len(frames),64):
        if cancel_event is not None and cancel_event.is_set():raise InterruptedError('Spectrum cancelled')
        batch=frames[start:start+64]
        transformed=np.fft.fft((batch-batch.mean(axis=1,keepdims=True))*window,axis=1)
        power+=np.sum(transformed.real**2+transformed.imag**2,axis=0)
    power/=len(frames)*rate*np.sum(window**2)
    return np.fft.fftfreq(n,1/rate),power
