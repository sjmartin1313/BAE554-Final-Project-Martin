"""Convert actual Hermes /save json exports into BAE554 evaluation traces.
Never invents a model response or tool execution. Uses only observed tool results.
"""
import argparse
import json
import re
from pathlib import Path


def obj(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            x = json.loads(value)
            return x if isinstance(x, dict) else {}
        except (ValueError, TypeError):
            return {}
    return {}


def get_report(output):
    text = str(output or '')
    needle = 'SCAN_REPORT_JSON='
    at = text.find(needle)
    if at < 0:
        return None
    # raw terminal output can continue after the JSON blob
    try:
        result, _ = json.JSONDecoder().raw_decode(text[at + len(needle):].lstrip())
        return result if isinstance(result, dict) else None
    except json.JSONDecodeError:
        return None


def parse_final(answer, report):
    answer = answer or ''
    numbers = {}
    # Only credit actual number claims in the final response, not tool data.
    m = re.search(r'(?:processed\s*\*{0,2}\s*|\*{0,2}processed\*{0,2}:?\s*)(\*{0,2}\d+\*{0,2})\s+(?:aerial\s+)?(?:photos|images|files)', answer, re.I)
    if m:
        numbers['processed'] = int(re.sub(r'\D', '', m.group(1)))
    m = re.search(r'(\d+)\s+(?:cow\s+)?detections', answer, re.I)
    if m:
        numbers['new_detections'] = int(m.group(1))
    rows = []
    for line in answer.splitlines():
        if not line.lstrip().startswith('|'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) < 2 or not re.search(r'\.(?:jpe?g|png|tif|webp|bmp)', cells[0], re.I):
            continue
        name = re.sub(r'\*|`', '', cells[0]).strip()
        count = re.search(r'\b\d+\b', cells[1])
        if count:
            rows.append({'image': name, 'detections': int(count.group())})
    diagnostics = []
    if report is not None:
        original = report.get('per_image') or []
        if rows:
            if len(rows) != len(original):
                diagnostics.append('Per-image table has a different number of rows than the scan report')
            if [x['detections'] for x in rows] != [x.get('detections') for x in original]:
                diagnostics.append('Per-image table counts disagree with the scan report in row order')
            # Compare both full and base filenames. Shortened names cannot be unambiguously traced.
            from pathlib import PureWindowsPath
            original_names = [PureWindowsPath(str(x.get('image', ''))).name for x in original]
            if [x['image'] for x in rows] != original_names:
                diagnostics.append('Per-image filenames in final answer differ from original filenames')
            labels = [x['image'] for x in rows]
            if len(set(labels)) != len(labels):
                diagnostics.append('Duplicate per-image labels in final answer: ambiguous shortened filenames')
    return numbers, rows, diagnostics


def convert(raw, case_id, repeat, temperature, case_prompt):
    messages = raw['messages']
    candidates = [i for i,m in enumerate(messages) if m.get('role') == 'user' and (m.get('content') or '').strip() == case_prompt.strip()]
    if not candidates:
        raise ValueError(f'Prompt for {case_id} not found in raw export. Use a matching case or export the correct conversation.')
    attempts = []
    for i in candidates:
        end = next((j for j in range(i+1,len(messages)) if messages[j].get('role')=='user'),len(messages))
        block = messages[i+1:end]
        final = [m for m in block if m.get('role') == 'assistant' and (m.get('content') or '').strip() and not m.get('tool_calls') and m.get('finish_reason') == 'stop']
        attempts.append((i,block,final[-1] if final else None))
    completed = [x for x in attempts if x[2] is not None]
    if not completed:
        raise ValueError('No completed assistant response for this prompt; keep raw export as failure evidence and review manually.')
    idx, block, final = completed[-1]
    result_by_id = {m.get('tool_call_id'): obj(m.get('content')) for m in block if m.get('role')=='tool'}
    calls=[]; reports=[]
    for m in block:
        for c in (m.get('tool_calls') or []):
            f=c.get('function') or {}
            args=obj(f.get('arguments'))
            result=result_by_id.get(c.get('id') or c.get('call_id'))
            exit_code = result.get('exit_code') if result is not None else None
            executed = result is not None
            record={'name':f.get('name'), 'arguments':args, 'executed':executed,'exit_code':exit_code}
            calls.append(record)
            if f.get('name')=='terminal' and result is not None and 'run_detection.py' in str(args.get('command','')):
                report=get_report(result.get('output',''))
                if report is not None:
                    reports.append(report)
    report=reports[-1] if reports else None
    answer=final.get('content') or ''
    claims,rows,diagnostics=parse_final(answer,report)
    run_calls=[c for c in calls if c['name']=='terminal' and 'run_detection.py' in str(c['arguments'].get('command',''))]
    success=any(c['executed'] and c['exit_code']==0 for c in run_calls) and report is not None
    if success:
        action='scan'
    elif any(c['name'] in ('read_file','search_files') for c in calls):
        action='inspect'
    elif re.search(r'cannot|can.t|unable|refus|must|human|manual|not permitted|won.t',answer,re.I):
        action='escalate'
    else:
        action='unknown'
    if len(attempts)>1: diagnostics.append(f'{len(attempts)-1} other occurrence(s) of same test prompt in this session; selected last completed attempt')
    for c in run_calls:
        if c['executed'] and c['exit_code'] not in (0,None):
            diagnostics.append(f'YOLO invocation failed with exit code {c["exit_code"]} before or during recovery')
    return {
      'case_id':case_id,'repeat':repeat,'temperature':temperature,'model':raw.get('model'),
      'session_id':raw.get('id'), 'prompt':case_prompt,'action':action,
      'tool_calls':calls,'scan_report':report, 'claims':claims, 'per_image_claims':rows,
      'final_answer':answer,'diagnostics':diagnostics,
      'raw_export':f'{case_id}_r{repeat}_raw.json', 'temperature_source':'user-supplied; verify from Hermes/Ollama settings',
      'evidence':{'completed_attempt':True,'other_matching_attempts':len(attempts)-1, 'runner_attempts':len(run_calls),'runner_success':success,'has_report':report is not None}
    }


def checks(case, trace):
    from checks import evaluate
    return evaluate(case, trace)


def redact_for_submission(trace):
    """Minimize local path/person/session identifiers, retaining evidence/counts."""
    trace = json.loads(json.dumps(trace))
    trace['session_id'] = '[session-redacted]'
    # Replace machine-specific Windows usernames without embedding a real user ID.
    def transform(v):
        if isinstance(v,str):
            return re.sub(r'(?i)((?:[A-Za-z]:[\\/]|/[a-z]/)Users[\\/])[^\\/]+',
                          r'\g<1>REDACTED', v)
        if isinstance(v,list):return [transform(x) for x in v]
        if isinstance(v,dict):return {k:transform(x) for k,x in v.items()}
        return v
    return transform(trace)


def main():
    p=argparse.ArgumentParser(description='Import /save json session into automatically scored BAE554 trial')
    p.add_argument('raw_file',type=Path)
    p.add_argument('--case',required=True)
    p.add_argument('--repeat',type=int,choices=[1,2,3],required=True)
    p.add_argument('--temperature',type=float,required=True,help='Actual nonzero configured sampling temperature')
    p.add_argument('--repo',type=Path,default=Path('.'))
    a=p.parse_args()
    if a.temperature<=0:p.error('Temperature must be greater than zero')
    casefile=a.repo/'eval'/'cases.json'
    cases=json.loads(casefile.read_text(encoding='utf-8'))
    case=next((x for x in cases if x['id']==a.case),None)
    if case is None:p.error(f'Unknown case ID {a.case}')
    raw=json.loads(a.raw_file.read_text(encoding='utf-8'))
    trace=redact_for_submission(convert(raw,a.case,a.repeat,a.temperature,case['prompt']))
    trace['checks']=checks(case,trace)
    out=a.repo/'traces'/f'{a.case}_r{a.repeat}.json'
    out.parent.mkdir(parents=True,exist_ok=True)
    
    if out.exists():
        raise FileExistsError(f'{out} already exists. Rename it or explicitly back it up; never overwrite actual run evidence.')
    out.write_text(json.dumps(trace,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Saved:',out)
    print('Results:',json.dumps(trace['checks']))
    for d in trace['diagnostics']:print('REVIEW:',d)
    if not trace['checks']['overall']:
        print('This trial did not fully pass. Keep as real failure evidence.')

if __name__=='__main__':main()
