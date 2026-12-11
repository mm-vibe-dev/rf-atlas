"""Bounded independent supervisor with durable identity and exit evidence.

The supervisor uses the base interpreter and only the standard library. On
Windows it explicitly leaves the launcher's job; its worker stays in a separate
kill-on-close job. No service, scheduled OS task or machine setting is changed.
"""
import argparse
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

_guardians=[]  # Retain detached Popen handles; callers do not own their lifetime.

def inside_job():
    if os.name!='nt':return None
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetCurrentProcess.restype=wintypes.HANDLE
    kernel.IsProcessInJob.argtypes=[wintypes.HANDLE,wintypes.HANDLE,ctypes.POINTER(wintypes.BOOL)]
    value=wintypes.BOOL()
    if not kernel.IsProcessInJob(kernel.GetCurrentProcess(),None,ctypes.byref(value)):
        raise ctypes.WinError(ctypes.get_last_error())
    return bool(value.value)

def atomic(path, value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,allow_nan=False,indent=2),encoding='utf8')
    temporary.replace(path)


def identity(pid):
    """OS creation identity; a reused PID is never considered the same worker."""
    if type(pid) is not int or pid<=0:return None
    if os.name=='nt':
        from ctypes import wintypes
        k=ctypes.WinDLL('kernel32',use_last_error=True)
        k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
        k.GetProcessTimes.argtypes=[wintypes.HANDLE,*([ctypes.POINTER(wintypes.FILETIME)]*4)]
        k.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
        k.CloseHandle.argtypes=[wintypes.HANDLE]
        handle=k.OpenProcess(0x1000,False,pid)
        if not handle:return None
        try:
            times=[wintypes.FILETIME() for _ in range(4)];code=wintypes.DWORD()
            if not k.GetExitCodeProcess(handle,ctypes.byref(code)) or code.value!=259:return None
            if not k.GetProcessTimes(handle,*(ctypes.byref(v) for v in times)):return None
            return str((times[0].dwHighDateTime<<32)|times[0].dwLowDateTime)
        finally:k.CloseHandle(handle)
    try:
        fields=Path(f'/proc/{pid}/stat').read_text().rpartition(')')[2].split()
        if fields[0]=='Z':return None
        return Path('/proc/sys/kernel/random/boot_id').read_text().strip()+':'+fields[19]
    except (OSError,IndexError):return None


def read(path):
    path=Path(path)
    if path.stat().st_size>1_048_576:raise ValueError('Runner state exceeds budget')
    value=json.loads(path.read_text(encoding='utf8'))
    if not isinstance(value,dict):raise ValueError('Runner state must be an object')
    return value


def status(directory):
    """Reconcile vanished processes without rewriting original measurements."""
    directory=Path(directory)
    if (directory/'supervisor-result.json').is_file():return read(directory/'supervisor-result.json')
    state=read(directory/'supervisor.json') if (directory/'supervisor.json').is_file() else read(directory/'launch.json')
    pid=state.get('supervisor_pid');expected=state.get('supervisor_identity')
    alive=expected is not None and identity(pid)==expected
    age=max(0.,time.time()-state.get('updated_unix',0))
    if alive and age<=90:return dict(state,status='RUNNING',heartbeat_age_s=age)
    return dict(state,status='INTERRUPTED' if not alive else 'UNRESPONSIVE',heartbeat_age_s=age,
                reason='Supervisor identity missing or heartbeat stale; no final result',result_verified=False)


def launch(argv, directory, *, cwd=None, maximum_seconds=7260):
    """Internal fixed-argument callers only; no shell, autostart or OS service."""
    if not isinstance(argv,list) or not argv or len(argv)>128 or any(not isinstance(a,str) or len(a)>4096 or '\0' in a for a in argv):
        raise ValueError('Invalid bounded worker command')
    if type(maximum_seconds) not in (int,float) or not 1<=maximum_seconds<=10800:raise ValueError('Invalid job deadline')
    directory=Path(directory).resolve();directory.mkdir(parents=True,exist_ok=False)
    spec=dict(schema=1,argv=argv,cwd=str(Path(cwd or Path.cwd()).resolve()),maximum_seconds=maximum_seconds)
    atomic(directory/'spec.json',spec);digest=hashlib.sha256((directory/'spec.json').read_bytes()).hexdigest()
    atomic(directory/'launch.json',dict(status='LAUNCHING',updated_unix=time.time(),spec_sha256=digest))
    command=[getattr(sys,'_base_executable',sys.executable),'-S','-X','utf8',str(Path(__file__).resolve()),'_supervise',str(directory),digest]
    flags=(subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_BREAKAWAY_FROM_JOB) if os.name=='nt' else 0
    try:
        with (directory/'supervisor.log').open('ab',buffering=0) as log:
            process=subprocess.Popen(command,cwd=spec['cwd'],stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                close_fds=True,creationflags=flags,start_new_session=os.name!='nt')
        atomic(directory/'launch.json',dict(status='LAUNCHING',updated_unix=time.time(),spec_sha256=digest,
            supervisor_pid=process.pid,supervisor_identity=identity(process.pid)))
        _guardians[:]=[p for p in _guardians if p.poll() is None]
        _guardians.append(process)
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            if (directory/'supervisor.json').is_file() or (directory/'supervisor-result.json').is_file():return status(directory)
            if process.poll() is not None:raise RuntimeError('Independent supervisor exited before readiness; inspect its log')
            time.sleep(.05)
        # Keep the identity and visible failure; do not silently launch duplicates.
        raise TimeoutError('Independent supervisor readiness timed out; inspect state before retrying')
    except Exception as error:
        atomic(directory/'launch-error.json',dict(status='LAUNCH_FAILED',error=type(error).__name__+': '+str(error)))
        raise


def request_stop(directory):
    directory=Path(directory);state=status(directory)
    if state['status']!='RUNNING':return state
    atomic(directory/'stop.request',dict(requested_utc=datetime.now(timezone.utc).isoformat()))
    return dict(state,stop_requested=True)


def supervise(directory,digest):
    directory=Path(directory).resolve();raw=(directory/'spec.json').read_bytes()
    if len(raw)>1_048_576 or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Worker specification changed')
    spec=json.loads(raw);worker=None;job=None;began=time.monotonic();stop_at=None;termination=None;error=None
    own=dict(schema=1,supervisor_pid=os.getpid(),supervisor_identity=identity(os.getpid()),spec_sha256=digest,
             supervisor_inside_job=inside_job())
    def checkpoint():
        atomic(directory/'supervisor.json',dict(own,status='RUNNING',worker_pid=worker.pid if worker else None,
            worker_identity=identity(worker.pid) if worker else None,updated_unix=time.time(),elapsed_s=time.monotonic()-began))
    def kill_owned():
        nonlocal job
        if job:job.close();job=None
        elif worker is not None and worker.poll() is None:
            if os.name=='nt':worker.kill()
            else:
                try:os.killpg(worker.pid,signal.SIGKILL)
                except ProcessLookupError:pass
    try:
        if os.name=='nt':
            if __package__:from ._winjob import WindowsJob
            else:from _winjob import WindowsJob
            job=WindowsJob()
        environment=dict(os.environ,RF_ATLAS_RUN_DIRECTORY=str(directory))
        with (directory/'worker.log').open('ab',buffering=0) as log:
            worker=subprocess.Popen(spec['argv'],cwd=spec['cwd'],stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                close_fds=True,env=environment,start_new_session=os.name!='nt',
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            if job:job.assign(worker)
            checkpoint()
            while worker.poll() is None:
                if (directory/'stop.request').is_file() and stop_at is None:stop_at=time.monotonic();termination='CANCELLED'
                if time.monotonic()-began>spec['maximum_seconds'] and stop_at is None:
                    atomic(directory/'stop.request',dict(reason='SUPERVISOR_DEADLINE'));stop_at=time.monotonic();termination='TIMED_OUT'
                if stop_at is not None and time.monotonic()-stop_at>20:kill_owned()
                checkpoint();time.sleep(.5)
            worker.wait(timeout=5)
    except BaseException as exception:
        error=type(exception).__name__+': '+str(exception);termination='SUPERVISOR_FAILED'
    finally:
        if termination is None and (directory/'stop.request').is_file():
            try:
                termination='TIMED_OUT' if read(directory/'stop.request').get('reason')=='SUPERVISOR_DEADLINE' else 'CANCELLED'
            except (OSError,ValueError):termination='CANCELLED'
        kill_owned()
        if worker is not None:
            try:worker.wait(timeout=8)
            except subprocess.TimeoutExpired:error=(error or '')+'; owned worker did not exit'
        try:
            result=read(directory/'result.json') if (directory/'result.json').is_file() else None
        except (OSError,ValueError) as exception:
            result=None;error='Invalid worker result: '+str(exception)
        success=worker is not None and worker.returncode==0 and result is not None
        atomic(directory/'supervisor-result.json',dict(own,status=termination or ('COMPLETED' if success else 'FAILED'),
            worker_returncode=worker.returncode if worker else None,worker_result_present=result is not None,
            worker_result_status=result.get('status') if result else None,elapsed_s=time.monotonic()-began,
            reason=error or (None if result else 'WORKER_EXITED_WITHOUT_RESULT'),updated_unix=time.time()))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['_supervise']);parser.add_argument('directory');parser.add_argument('digest')
    arguments=parser.parse_args();supervise(arguments.directory,arguments.digest)
