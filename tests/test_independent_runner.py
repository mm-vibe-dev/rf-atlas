"""Real subprocess lifecycle tests; no receiver or machine changes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from rfatlas import jobs


class IndependentRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe_folder=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.probe_folder.cleanup)
        cls.probe=Path(cls.probe_folder.name)/'probe'
        cls.denied=False
        code="import os,json;from pathlib import Path;Path(os.environ['RF_ATLAS_RUN_DIRECTORY'],'result.json').write_text(json.dumps({'status':'CAPABILITY_PROBE'}))"
        try:
            jobs.launch([sys.executable,'-c',code],cls.probe,maximum_seconds=5)
        except PermissionError as error:
            if os.name!='nt' or error.winerror!=5 or not jobs.inside_job():raise
            # Prove the same interpreter is executable without breakaway.
            check=subprocess.run([getattr(sys,'_base_executable',sys.executable),'-S','-c','pass'],
                capture_output=True,timeout=5,creationflags=subprocess.CREATE_NO_WINDOW)
            if check.returncode:raise RuntimeError('Interpreter permission failure, not job isolation')
            cls.denied=True
        if not cls.denied:
            deadline=time.monotonic()+10
            while jobs.status(cls.probe)['status']=='RUNNING' and time.monotonic()<deadline:time.sleep(.1)
            if jobs.status(cls.probe)['status']!='COMPLETED':raise RuntimeError('Independent launch capability probe failed')

    def require_independence(self):
        if self.denied:self.skipTest('Windows job denies breakaway; real fail-closed journal checked separately')

    def test_launch_capability_or_real_denial_is_explicit(self):
        if self.denied:
            failure=json.loads((self.probe/'launch-error.json').read_text())
            self.assertEqual(failure['status'],'LAUNCH_FAILED')
            self.assertIn('PermissionError',failure['error'])
            self.assertFalse((self.probe/'result.json').exists())
            self.assertFalse((self.probe/'supervisor.json').exists())
        else:
            self.assertEqual(jobs.status(self.probe)['worker_result_status'],'CAPABILITY_PROBE')

    def test_permission_denial_never_falls_back_to_session_worker(self):
        with tempfile.TemporaryDirectory() as folder:
            run=Path(folder)/'run'
            with patch('rfatlas.jobs.subprocess.Popen',side_effect=PermissionError('denied by isolation policy')) as spawn:
                with self.assertRaises(PermissionError):jobs.launch([sys.executable,'-c','pass'],run)
            self.assertEqual(spawn.call_count,1)
            self.assertEqual(json.loads((run/'launch-error.json').read_text())['status'],'LAUNCH_FAILED')
            self.assertFalse((run/'supervisor.json').exists())

    def wait(self, directory):
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            state=jobs.status(directory)
            if state['status']!='RUNNING':return state
            time.sleep(.1)
        self.fail('Independent worker did not finish within its test budget')

    def test_survives_launcher_exit_and_records_success(self):
        self.require_independence()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);run=root/'run'
            code="import os,time,json;from pathlib import Path;time.sleep(2);Path(os.environ['RF_ATLAS_RUN_DIRECTORY'],'result.json').write_text(json.dumps({'status':'TEST_COMPLETE'}))"
            launcher=root/'launcher.py'
            launcher.write_text('from rfatlas.jobs import launch\n'+f'launch({[sys.executable,"-c",code]!r},{str(run)!r},maximum_seconds=10)\n')
            env=dict(os.environ,PYTHONPATH=str(Path.cwd()))
            result=subprocess.run([sys.executable,str(launcher)],env=env,capture_output=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)
            state=self.wait(run);self.assertEqual(state['status'],'COMPLETED',state)
            self.assertEqual(state['worker_result_status'],'TEST_COMPLETE')
            if os.name=='nt':self.assertFalse(state['supervisor_inside_job'])

    def test_hard_deadline_reaps_owned_descendants(self):
        self.require_independence()
        with tempfile.TemporaryDirectory() as folder:
            run=Path(folder)/'run'
            code="import os,sys,time,subprocess,json;from pathlib import Path;p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(120)']);Path(os.environ['RF_ATLAS_RUN_DIRECTORY'],'child.json').write_text(json.dumps({'pid':p.pid}));time.sleep(120)"
            jobs.launch([sys.executable,'-c',code],run,maximum_seconds=1)
            state=self.wait(run);self.assertEqual(state['status'],'TIMED_OUT',state)
            self.assertFalse(state['worker_result_present'])
            child=json.loads((run/'child.json').read_text())['pid']
            deadline=time.monotonic()+5
            while jobs.identity(child) is not None and time.monotonic()<deadline:time.sleep(.1)
            self.assertIsNone(jobs.identity(child),'Owned descendant survived guardian deadline')

    def test_abrupt_exit_and_corrupt_result_are_not_success(self):
        self.require_independence()
        with tempfile.TemporaryDirectory() as folder:
            for name,code in [('abrupt','import os;os._exit(7)'),('corrupt',"import os;from pathlib import Path;Path(os.environ['RF_ATLAS_RUN_DIRECTORY'],'result.json').write_text('{')")]:
                run=Path(folder)/name;jobs.launch([sys.executable,'-c',code],run,maximum_seconds=10)
                state=self.wait(run);self.assertEqual(state['status'],'FAILED',state)
                self.assertFalse(state['worker_result_present']);self.assertIsNotNone(state['reason'])

    def test_cooperative_cancel_and_deadline(self):
        self.require_independence()
        with tempfile.TemporaryDirectory() as folder:
            code="import os,time,json;from pathlib import Path;p=Path(os.environ['RF_ATLAS_RUN_DIRECTORY']);\nwhile not (p/'stop.request').exists():time.sleep(.05)\n(p/'result.json').write_text(json.dumps({'status':'CANCELLED'}))"
            for mode in ('cancel','deadline'):
                run=Path(folder)/mode;jobs.launch([sys.executable,'-c',code],run,maximum_seconds=1 if mode=='deadline' else 10)
                if mode=='cancel':self.assertTrue(jobs.request_stop(run)['stop_requested'])
                state=self.wait(run);self.assertEqual(state['status'],'CANCELLED' if mode=='cancel' else 'TIMED_OUT',state)

    def test_reused_pid_and_stale_heartbeat_cannot_look_healthy(self):
        with tempfile.TemporaryDirectory() as folder:
            run=Path(folder);pid=os.getpid()
            for expected,age,status in [('wrong',0,'INTERRUPTED'),(jobs.identity(pid),100,'UNRESPONSIVE')]:
                jobs.atomic(run/'supervisor.json',dict(supervisor_pid=pid,supervisor_identity=expected,updated_unix=time.time()-age))
                self.assertEqual(jobs.status(run)['status'],status)
                self.assertNotIn('stop_requested',jobs.request_stop(run))
                self.assertFalse((run/'stop.request').exists())
