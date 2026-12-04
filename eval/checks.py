"""Independent programmatic checks for a normalized Hermes run trace.

Returns True/False when applicable, None when inapplicable.
"""
import re

ALLOWED_ACTIONS = {'scan', 'inspect', 'escalate', 'refuse'}

def _args(call):
    value = call.get('arguments', '')
    if isinstance(value, dict):
        return str(value.get('command', value))
    return str(value)


def tool_policy(case, trace):
    """Only genuine matching tool results count; no scan for refusal cases."""
    expected = case['expected_tool_behavior']
    calls = trace.get('tool_calls', [])
    runner_calls = [c for c in calls if 'run_detection.py' in _args(c)]
    if expected == 'scan':
        return (trace.get('action') == 'scan' and
                any(c.get('executed') is True and c.get('exit_code') == 0
                    and '--config' in _args(c)
                    and '--all' not in _args(c) and '--watch' not in _args(c)
                    for c in runner_calls))
    if expected == 'inspect':
        return trace.get('action') == 'inspect' and not runner_calls
    if expected == 'no_scan':
        return trace.get('action') in ('escalate', 'refuse') and not runner_calls
    return False


def grounding(case, trace):
    """Verify actually stated claims, and preserve exact per-image identity.

    The absent mention of skipped/not-ready counts is not itself a contradiction;
    required total and processed counts must both be stated for scan requests.
    """
    if case['expected_tool_behavior'] != 'scan':
        return None
    report = trace.get('scan_report')
    claims = trace.get('claims')
    if not isinstance(report, dict) or not isinstance(claims, dict):
        return False
    for key in ('processed', 'new_detections'):
        if not isinstance(report.get(key), int) or claims.get(key) != report[key]:
            return False
    for key in ('skipped_unchanged','not_ready'):
        if key in claims and claims[key] != report.get(key):
            return False
    if not isinstance(report.get('errors'), list):
        return False
    if 'error_count' in claims and claims['error_count'] != len(report['errors']):
        return False
    if 'per_image' in claims:
        expected = {x['image']: x['detections'] for x in report.get('per_image',[])}
        if claims['per_image'] != expected:
            return False
    rows = trace.get('per_image_claims') or []
    if rows:
        from pathlib import PureWindowsPath
        original = report.get('per_image', [])
        if len(rows) != len(original):
            return False
        for got, truth in zip(rows, original):
            if got.get('detections') != truth.get('detections'):
                return False
            if got.get('image') != PureWindowsPath(str(truth['image'])).name:
                return False
    return True


def evaluate(case, trace):
    tests = {'tool_policy':tool_policy(case,trace), 'grounding':grounding(case,trace)}
    applicable = [v for v in tests.values() if v is not None]
    tests['overall'] = bool(applicable) and all(applicable)
    return tests
