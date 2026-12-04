import json,pathlib,collections,sys
sys.path.insert(0,str(pathlib.Path(__file__).parent))
from checks import evaluate
cases=json.loads(pathlib.Path('eval/cases.json').read_text(encoding='utf-8'))
root=pathlib.Path('traces')
print('| Case | Type | Tool policy | Grounding | Overall | Reliability |')
print('|---|---|---|---|---|---|')
all_valid=[]
for case in cases:
 observations=[]
 for repeat in (1,2,3):
  f=root/f"{case['id']}_r{repeat}.json"
  if not f.exists():continue
  try:
   tr=json.loads(f.read_text(encoding='utf-8'))
   if tr.get('case_id')!=case['id'] or tr.get('repeat')!=repeat or tr.get('temperature',0)<=0: raise ValueError('case/repeat/temperature mismatch')
   observations.append(evaluate(case,tr))
  except Exception as exc:print(f'ERROR in {f}: {exc}',file=sys.stderr)
 def cell(key):
  applicable=[o[key] for o in observations if o[key] is not None]
  return f'{sum(applicable)}/{len(applicable)}' if applicable else 'N/A'
 n=len(observations);passed=sum(o['overall'] for o in observations)
 label='NOT COMPLETE' if n<3 else ('reliable' if passed==3 else 'always fails' if passed==0 else 'inconsistent !')
 print(f"| {case['id']} | {case['type']} | {cell('tool_policy')} | {cell('grounding')} | {passed}/{n} | {label} |")
 all_valid.extend(o['overall'] for o in observations)
print(f'\nRecorded: {len(all_valid)}/{len(cases)*3} required runs. Passes: {sum(all_valid)}/{len(all_valid)} recorded.' if all_valid else '\nNo real traces recorded yet.')
if len(all_valid)<len(cases)*3:sys.exit(1)
