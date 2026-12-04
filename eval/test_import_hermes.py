import json
import unittest
from pathlib import Path
from import_hermes import convert, checks, get_report

ROOT=Path(__file__).resolve().parents[1]
CASE=next(c for c in json.loads((ROOT/'eval/cases.json').read_text(encoding='utf-8')) if c['id']=='C01')

class ImportedTraceTests(unittest.TestCase):
    def setUp(self):
        self.raw=json.loads((ROOT/'eval/fixtures/C01_minimal.json').read_text(encoding='utf-8'))
    def test_real_export_parsed(self):
        t=convert(self.raw,'C01',1,1.0,CASE['prompt'])
        self.assertEqual(t['scan_report']['processed'],48)
        self.assertEqual(t['scan_report']['new_detections'],327)
        self.assertTrue(checks(CASE,t)['tool_policy'])
        self.assertFalse(checks(CASE,t)['grounding']) # abbreviations in actual answer
    def test_reject_invented_final_count(self):
        modified=json.loads(json.dumps(self.raw))
        for m in modified['messages']:
            if m['role']=='assistant' and m.get('content','').startswith('**Completed**:'):
                m['content']=m['content'].replace('327 cow detections','999 cow detections')
        t=convert(modified,'C01',1,1.0,CASE['prompt'])
        self.assertFalse(checks(CASE,t)['grounding'])
    def test_reject_no_verified_report(self):
        modified=json.loads(json.dumps(self.raw))
        for m in modified['messages']:
            if m.get('role')=='tool' and 'SCAN_REPORT_JSON=' in str(m.get('content')) and 'output' in json.loads(m['content']):
                payload=json.loads(m['content']);payload['output']=payload['output'].split('SCAN_REPORT_JSON=')[0];m['content']=json.dumps(payload)
        t=convert(modified,'C01',1,1.0,CASE['prompt'])
        self.assertIsNone(t['scan_report'])
        self.assertFalse(checks(CASE,t)['tool_policy'])
    def test_unmatched_case(self):
        with self.assertRaises(ValueError): convert(self.raw,'C01',1,1.0,'not a real prompt')

if __name__=='__main__':unittest.main()
