"""Interactive template for recording a REAL Hermes run, not generating one."""
import json, pathlib, sys
if len(sys.argv)!=3:
 print('Usage: python eval/record_trace.py C01 1');sys.exit(2)
case_id,repeat=sys.argv[1],int(sys.argv[2])
cases=json.loads(pathlib.Path('eval/cases.json').read_text(encoding='utf-8'))
case=next((c for c in cases if c['id']==case_id),None)
if not case or repeat not in (1,2,3):raise ValueError('Unknown case or repeat')
path=pathlib.Path('traces')/f'{case_id}_r{repeat}.json'
if path.exists():raise FileExistsError(path)
print('Enter REAL evidence from Hermes. Do not represent text-generated pseudo-calls as executed.')
print('Prompt:',case['prompt'])
action=input('Observed action [scan/inspect/escalate/refuse]: ').strip()
if action not in ('scan','inspect','escalate','refuse'):raise ValueError('Invalid action')
raw=input('Paste actual tool calls JSON array, or []: ').strip()
calls=json.loads(raw)
report_input=input('Paste actual SCAN_REPORT_JSON payload (or null): ').strip()
report=json.loads(report_input)
print('Write agent answer in a temporary UTF-8 text file to preserve multiline content.')
response_file=pathlib.Path(input('Path to answer text file: ').strip())
response=response_file.read_text(encoding='utf-8')
claims=None
if action=='scan':
 print('Transcribe only counts explicitly stated by agent, not values copied from expected report.')
 claims=json.loads(input('Claims JSON object (processed,new_detections,skipped_unchanged,not_ready,error_count,per_image): '))
trace={'case_id':case_id,'repeat':repeat,'temperature':float(input('Actual temperature (>0): ')),'model':input('Actual model tag: ').strip(), 'source':'hermes','action':action,'tool_calls':calls,'scan_report':report,'claims':claims,'agent_response':response,'notes':input('Notes: ')}
path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(trace,indent=2),encoding='utf-8')
print('Saved:',path,'(review file for identifiers before publication)')
