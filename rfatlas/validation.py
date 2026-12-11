"""Receive-only live validation with an independent, bounded supervisor."""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import threading
import time
from . import jobs


def worker(directory, seconds, frequency, port):
    from .config import load_config
    from .runtime import RuntimeSupervisor
    from .dashboard import create_dashboard_server
    from .hardware import RTLBackend
    directory=Path(directory);runtime=None;server=None;thread=None;started=None
    result=dict(status='FAILED',target_s=seconds,raw_iq_recording=False,continuous_audio_recording=False,
                infrastructure_changes=False,worker_pid=os.getpid(),worker_identity=jobs.identity(os.getpid()))
    config=replace(load_config(),root=(directory/'runtime').resolve())
    try:
        runtime=RuntimeSupervisor(config)
        server=create_dashboard_server(config.root,port=port,runtime=runtime)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        url=f'http://127.0.0.1:{server.server_port}/#monitor'
        params=dict(frequency_hz=frequency,mode='WFM',sample_rate=1024000,gain='29.7',squelch=False,mute=False,decode_enabled=False)
        runtime.monitor.start(params);started=time.monotonic()
        initial=runtime.monitor.status(include_waterfall=False);settings=dict(initial['settings'])
        unverified=0;last_logged=-1;polls=0;non_silent_polls=0
        try:
            import psutil
            process=psutil.Process();process.cpu_percent(None)
        except ImportError:process=None
        maximum_rss=0;cpu_total=0;status='RUNNING'
        with (directory/'measurements.jsonl').open('w',encoding='utf8') as log:
            while time.monotonic()-started<seconds:
                if (directory/'stop.request').is_file():status='CANCELLED';break
                runtime.monitor.heartbeat();state=runtime.monitor.status(include_waterfall=False)
                health=state['acquisition_health'];metrics=state['metrics'];elapsed=time.monotonic()-started
                if not state['active']:status='ACQUISITION_FAILED';result['error']=state.get('error');break
                if state['settings']!=settings:status='SETTINGS_CHANGED_DURING_TEST';break
                if not health['sample_delivery_verified']:unverified+=1
                polls+=1
                if (metrics.get('audio_rms') or 0)>0.0001:non_silent_polls+=1
                rss=process.memory_info().rss if process else None;cpu=process.cpu_percent(None) if process else None
                maximum_rss=max(maximum_rss,rss or 0);cpu_total+=cpu or 0
                snapshot=dict(status=status,elapsed_s=elapsed,target_s=seconds,url=url,worker_pid=os.getpid(),
                    received_iq_bytes=health['received_iq_bytes'],sample_duration_s=health['sample_duration_s'],
                    acquisition_health=health,continuity=metrics.get('continuity',{}),audio_health=state['audio_health'],
                    audio_rms=metrics.get('audio_rms'),adc_clip_fraction=metrics.get('adc_clip_fraction'),
                    unverified_polls=unverified,rss_bytes=rss,cpu_percent=cpu,updated_unix=time.time())
                jobs.atomic(directory/'progress.json',snapshot)
                if int(elapsed)//10!=last_logged:
                    last_logged=int(elapsed)//10;log.write(json.dumps(snapshot)+'\n');log.flush()
                time.sleep(1)
            else:status='COMPLETED'
        final=runtime.monitor.status(include_waterfall=False);health=final['acquisition_health']
        continuity=final['metrics'].get('continuity',{})
        uninterrupted=(status=='COMPLETED' and health['sample_delivery_verified'] and not unverified
            and not continuity.get('dropped_iq_blocks',0)
            and not any(health[k] for k in ('read_timeouts','stalls','recovery_attempts')))
        result.update(status=status,elapsed_s=time.monotonic()-started,initial_health=initial['acquisition_health'],
            final_health=health,final_metrics=final['metrics'],uninterrupted_delivery=uninterrupted,
            unverified_polls=unverified,non_silent_polls=non_silent_polls,polls=polls,maximum_rss_bytes=maximum_rss,
            mean_process_cpu_percent=cpu_total/max(polls,1) if process else None,parameters=params,url=url,
            speaker_audibility='USER_CONFIRMED_PREVIOUS_PREVIEW_ONLY',
            timing_basis='Host monotonic span and delivered CU8 bytes at nominal rate; no hardware timestamps')
    except BaseException as error:
        result.update(status='INTERRUPTED' if isinstance(error,KeyboardInterrupt) else 'FAILED',error=type(error).__name__+': '+str(error))
    finally:
        cleanup=[]
        for action in ([runtime.close] if runtime else [])+([server.shutdown,server.server_close] if server else []):
            try:action()
            except Exception as error:cleanup.append(type(error).__name__+': '+str(error))
        if thread:thread.join(3)
        try:
            with RTLBackend(config).lock():result['receiver_released']=True
        except Exception as error:cleanup.append('Receiver lock: '+str(error));result['receiver_released']=False
        if cleanup:result.update(cleanup_errors=cleanup,status='CLEANUP_FAILED')
        result['finished_utc']=datetime.now(timezone.utc).isoformat()
        result['validation_passed']=(result['status']=='COMPLETED' and result.get('uninterrupted_delivery',False)
            and result.get('non_silent_polls',0)>0 and result.get('receiver_released',False))
        result.setdefault('elapsed_s',time.monotonic()-started if started else 0)
        jobs.atomic(directory/'result.json',result);jobs.atomic(directory/'progress.json',result)
    return 0 if result['status']=='COMPLETED' else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['start','status','stop','_worker']);parser.add_argument('directory',type=Path)
    parser.add_argument('--seconds',type=int,default=7200);parser.add_argument('--frequency',type=int,default=100000000)
    parser.add_argument('--port',type=int,default=0);args=parser.parse_args()
    if not 60<=args.seconds<=7200:parser.error('Target must be 60..7200 seconds')
    if not 87500000<=args.frequency<=108000000:parser.error('WFM validation requires an FM broadcast frequency')
    if args.port!=0 and not 1024<=args.port<=65535:parser.error('Invalid localhost port')
    directory=args.directory.resolve()
    if args.action=='_worker':return worker(directory,args.seconds,args.frequency,args.port)
    if args.action=='start':
        command=[sys.executable,'-X','utf8','-m','rfatlas.validation','_worker',str(directory),
                 '--seconds',str(args.seconds),'--frequency',str(args.frequency),'--port',str(args.port)]
        value=jobs.launch(command,directory,maximum_seconds=args.seconds+60)
    elif args.action=='stop':value=jobs.request_stop(directory)
    else:value=jobs.status(directory)
    print(json.dumps(value,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
