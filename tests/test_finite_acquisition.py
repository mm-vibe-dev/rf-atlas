"""Count-limited acquisitions must complete on CLIs with async count overruns."""
from pathlib import Path
import sys,tempfile,unittest
from unittest.mock import patch
from rfatlas.config import Config
from rfatlas.hardware import RTLBackend
from rfatlas.platforms import run_process
from rfatlas.iq import record,read_recording
from rfatlas.doctor import diagnose


class FiniteAcquisitionTests(unittest.TestCase):
    def backend(self,root,force_overrun=False):
        script=root/'receiver.py'
        script.write_text("import sys\nfrom pathlib import Path\na=sys.argv[1:]\nn=int(a[a.index('-n')+1])\n"
                          "overrun='-S' not in a or "+str(force_overrun)+"\n"
                          "Path(a[-1]).write_bytes(bytes([120,135])*(n*(2 if overrun else 1)))\n"
                          "print('Exact sample rate is: 250000.0 Hz',file=sys.stderr)\n")
        class Receiver(RTLBackend):
            def tool(self,name):return Path(sys.executable)
            def run(self,args,timeout,diagnostic_path=None):
                return run_process([sys.executable,str(script),*map(str,args[1:])],timeout,diagnostic_path)
        return Receiver(Config(root,lock_root=root/'locks'))

    def test_record_and_doctor_finish_at_exact_requested_count(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);backend=self.backend(root)
            path,meta=record(backend.config,backend,100000000,250000,.05,'15.7',offset=0)
            samples,loaded=read_recording(path)
            self.assertEqual(len(samples),12500);self.assertEqual(path.stat().st_size,25000)
            self.assertEqual(loaded['sha256'],meta['sha256'])
            with patch('rfatlas.doctor.RTLBackend',return_value=backend):report=diagnose(backend.config)
            self.assertTrue(report['receiver']['sample_delivery_verified'])
            self.assertEqual(len(report['receiver']['attempts']),1)
            self.assertEqual(report['receiver']['attempts'][0]['bytes'],100000)
            with backend.lock():pass

    def test_oversized_output_cannot_pass_finite_delivery_contract(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);backend=self.backend(root,True)
            with self.assertRaisesRegex(ValueError,'incomplete recording'):
                record(backend.config,backend,100000000,250000,.05,'15.7',offset=0)
            with patch('rfatlas.doctor.RTLBackend',return_value=backend):report=diagnose(backend.config)
            self.assertFalse(report['receiver']['sample_delivery_verified'])
            self.assertEqual(len(report['receiver']['attempts']),2)
            with backend.lock():pass
