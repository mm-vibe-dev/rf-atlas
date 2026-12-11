"""Frozen grouped CPU experiment. Never reads private RF or deploys a model."""
import argparse,hashlib,json,sys,time
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rfatlas.training import references,fit_nonlinear
from rfatlas.recognition import classify
from rfatlas.ai import infer,vector,load_model
from tools.evaluate_recognition import metrics

SEEDS=dict(development=20110000,validation=20120000,holdout=20199000)

def write_model(path,model):
    raw=json.dumps(model,sort_keys=True,allow_nan=False).encode()
    if len(raw)>131072:raise ValueError('Model exceeds safe JSON budget')
    path.write_bytes(raw);path.with_suffix('.sha256').write_text(hashlib.sha256(raw).hexdigest()+'\n')
    load_model(path)

def run(out,baseline):
    out.mkdir(parents=True,exist_ok=True)
    manifest=out/'partition-freeze.json'
    specification=dict(seeds=SEEDS,candidates=[dict(bandwidth=b,ridge=r) for b in (.05,.2,.5) for r in (.1,1.)],
        selection='Validation balanced accuracy, then macro F1; fixed rejection gates .65/.15',
        scope='New synthetic seeds from one generator family; no independent real-emitter holdout',
        baseline_sha256=hashlib.sha256(baseline.read_bytes()).hexdigest())
    if manifest.exists():assert json.loads(manifest.read_text())==specification
    else:manifest.write_text(json.dumps(specification,indent=2))
    def collect(split):
        path=out/(split+'-features.json')
        if path.exists():return json.loads(path.read_text())
        rows=[]
        for case,iq in references(split,SEEDS[split]):
            start=time.perf_counter();a=classify(iq,case['sample_rate'],analysis_level='forensic',max_seconds=2)
            if a['structural_features']['budget_exhausted']:raise TimeoutError('Incomplete bank')
            a['adc_amplitude_p95_counts']=float(np.quantile(abs(iq),.95)*127.5)
            rows.append(dict(case=case,input_sha256=hashlib.sha256(iq.astype('<c8').tobytes()).hexdigest(),analysis=a,dsp_ms=(time.perf_counter()-start)*1000))
            if len(rows)%24==0:print(split,len(rows),flush=True)
        path.write_text(json.dumps(rows,allow_nan=False));return rows
    training=collect('development');validation=collect('validation')
    assert not {r['case']['group'] for r in training}&{r['case']['group'] for r in validation}
    def evaluate(path,rows):
        output=[]
        for row in rows:
            case=row['case'];prediction=infer(row['analysis'],dict(sample_rate=case['sample_rate']),path)
            output.append(dict(case=case,truth=case['truth'],predicted=prediction['predicted_family'],modulation=prediction['predicted_modulation'],latency_ms=prediction['inference_duration_ms'],quality=prediction['signal_quality']))
        return dict(metrics=metrics(output),rows=output)
    candidates=[]
    for policy in specification['candidates']:
        path=out/f"candidate-{policy['bandwidth']}-{policy['ridge']}.json"
        model=fit_nonlinear([vector(r['analysis']) for r in training],[r['case'] for r in training],**policy)
        write_model(path,model);evaluation=evaluate(path,validation)
        candidates.append(dict(path=str(path),policy=policy,validation=evaluation['metrics']))
    best=max(candidates,key=lambda c:(c['validation']['balanced_accuracy'],c['validation']['macro_f1']))
    selected=Path(best['path']);frozen=dict(best,sha256=hashlib.sha256(selected.read_bytes()).hexdigest())
    (out/'selected-model.json').write_text(json.dumps(frozen,indent=2))
    # The holdout is extracted only after selection and checksum freeze.
    holdout=collect('holdout')
    assert not {r['case']['group'] for r in holdout}&{r['case']['group'] for r in training+validation}
    result=dict(partition_manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),candidates=candidates,selected=frozen,
        baseline_validation=evaluate(baseline,validation),selected_validation=evaluate(selected,validation),
        baseline_holdout=evaluate(baseline,holdout),selected_holdout=evaluate(selected,holdout),
        limitation=specification['scope'],deployed=False)
    (out/'benchmark.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v['metrics'] for k,v in result.items() if k.endswith(('validation','holdout'))},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--baseline',type=Path,required=True);a=p.parse_args();run(a.output,a.baseline)
