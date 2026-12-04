"""Batch-import all Hermes exports named C01_r1_raw.json, C01_r2_raw.json, etc."""
import argparse
import json
import re
from pathlib import Path
from import_hermes import convert, checks, redact_for_submission


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--temperature',type=float,required=True,help='Actual configured temperature (>0), not model default guess')
    parser.add_argument('--repo',type=Path,default=Path('.'))
    args=parser.parse_args()
    if args.temperature <= 0:parser.error('Temperature must exceed zero')
    root=args.repo/'traces'
    cases={c['id']:c for c in json.loads((args.repo/'eval/cases.json').read_text(encoding='utf-8'))}
    imports=0; skipped=0
    for path in sorted(root.glob('*_raw.json')):
        match=re.fullmatch(r'(C\d+)_r([123])_raw\.json',path.name)
        if not match:print('SKIP unrecognized filename',path.name);skipped+=1;continue
        case_id, rep=match.group(1),int(match.group(2))
        if case_id not in cases:print('SKIP unknown case',path.name);skipped+=1;continue
        dest=root/f'{case_id}_r{rep}.json'
        if dest.exists():print('SKIP already imported',dest.name);skipped+=1;continue
        try:
            raw=json.loads(path.read_text(encoding='utf-8'))
            trial=redact_for_submission(convert(raw,case_id,rep,args.temperature,cases[case_id]['prompt']))
            trial['checks']=checks(cases[case_id],trial)
            dest.write_text(json.dumps(trial,indent=2,ensure_ascii=False),encoding='utf-8')
            print(f'{path.name} -> {dest.name}; pass={trial["checks"]["overall"]}; warnings={len(trial["diagnostics"])}')
            imports+=1
        except (ValueError,KeyError,TypeError) as e:
            print('NEEDS HUMAN REVIEW',path.name,':',str(e));skipped+=1
    print('Imported',imports,'Skipped',skipped)

if __name__=='__main__':main()
