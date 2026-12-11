"""Owned subprocess restart succeeds only with delivered samples."""
from pathlib import Path
import subprocess,sys,tempfile,threading,time,unittest
from unittest.mock import patch
from rfatlas.config import Config
from rfatlas.monitor import LiveMonitor
from rfatlas.runtime import RuntimeSupervisor
from rfatlas.platforms import DeviceLock


class RecoveryTests(unittest.TestCase):
    def test_first_stalled_child_reaped_before_successful_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);config=Config(root,lock_root=root/'locks');monitor=LiveMonitor(config)
            stall=root/'stall.py';stall.write_text('import time\ntime.sleep(30)\n')
            stream=root/'stream.py';stream.write_text('import sys,time\nwhile True:\n sys.stdout.buffer.write(bytes([160,127])*25000);sys.stdout.buffer.flush();time.sleep(.1)\n')
            real=subprocess.Popen;children=[]
            def launch(*args,**kwargs):
                if children:self.assertIsNotNone(children[-1].poll(),'Old child still alive on restart')
                p=real([sys.executable,str(stall if not children else stream)],**kwargs);children.append(p);return p
            try:
                with patch.object(monitor.backend,'tool',return_value=Path(sys.executable)),patch('rfatlas.monitor.subprocess.Popen',side_effect=launch),patch('rfatlas.monitor.IQ_DELIVERY_TIMEOUT_S',.25):
                    result=monitor.start({'sample_rate':250000,'mode':'NFM'})
                    health=result['acquisition_health']
                    self.assertTrue(health['sample_delivery_verified'])
                    self.assertEqual(health['recovery_attempts'],1);self.assertEqual(health['verified_recoveries'],1)
                    self.assertGreater(health['received_iq_bytes'],0);self.assertEqual(len(children),2)
            finally:monitor.stop()
            self.assertTrue(all(p.poll() is not None for p in children))
            with DeviceLock(config.lock_root,'rtl-sdr'):pass

    def test_cancel_during_backoff_does_not_spawn_another_child(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);config=Config(root,lock_root=root/'locks');monitor=LiveMonitor(config)
            script=root/'stall.py';script.write_text('import time\ntime.sleep(30)\n')
            real=subprocess.Popen;children=[];errors=[]
            def launch(*args,**kwargs):
                p=real([sys.executable,str(script)],**kwargs);children.append(p);return p
            def start():
                try:monitor.start({'sample_rate':250000})
                except RuntimeError:errors.append('cancelled')
            with patch.object(monitor.backend,'tool',return_value=Path(sys.executable)),patch('rfatlas.monitor.subprocess.Popen',side_effect=launch),patch('rfatlas.monitor.IQ_DELIVERY_TIMEOUT_S',.25):
                t=threading.Thread(target=start);t.start()
                try:
                    deadline=time.monotonic()+5
                    while monitor.health.snapshot()['state']!='RECOVERING' and time.monotonic()<deadline:time.sleep(.01)
                    self.assertEqual(monitor.health.snapshot()['state'],'RECOVERING')
                    monitor.stop();t.join(5)
                    self.assertFalse(t.is_alive());self.assertEqual(len(children),1)
                finally:monitor.stop();t.join(5)
            with DeviceLock(config.lock_root,'rtl-sdr'):pass

    def test_new_survey_cannot_inherit_prior_monitor_health(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);runtime=RuntimeSupervisor(Config(root,lock_root=root/'locks'))
            try:
                runtime.receiver.update(status='available',sample_delivery_verified=True,health={'state':'RECEIVING'})
                with patch.object(runtime.scanner,'status',return_value=dict(active=True,status='running')):
                    state=runtime.status()['receiver']
                self.assertFalse(state['sample_delivery_verified']);self.assertNotIn('health',state)
                self.assertEqual(state['status'],'acquiring_unverified')
            finally:runtime.close()
