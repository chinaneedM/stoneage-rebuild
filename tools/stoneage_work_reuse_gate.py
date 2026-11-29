"""Deterministic work reuse gate; no network, writes, downloads or deletion."""
import hashlib
import json
import sys

FIELDS = ('module', 'source_identity', 'source_sha256', 'operation', 'scope', 'method_revision')
REOPEN = {'NEW_SOURCE_BYTES', 'NEW_FIELD_SCOPE', 'DECODER_FIX', 'CONTRADICTION', 'ARTIFACT_INTEGRITY_FAILURE', 'REQUIRED_INDEPENDENT_ACCEPTANCE'}


def work_key(task):
    if any(not isinstance(task.get(k), str) or not task[k].strip() for k in FIELDS):
        raise ValueError('missing stable task identity field')
    sha = task['source_sha256']
    if len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
        raise ValueError('source_sha256 must be verified lowercase hex')
    data = {k: task[k] for k in FIELDS}
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def decide(task, records):
    key = work_key(task)
    hits = [r for r in records if r.get('work_key') == key]
    if not hits:
        return 'NEW_SCOPE_REVIEW'
    for r in reversed(hits):
        status = r.get('status')
        if status not in {'VERIFIED', 'BLOCKED', 'PARTIAL'}:
            raise ValueError('unknown work status')
        reason = task.get('reopen_reason')
        evidence = task.get('reopen_evidence')
        if reason in REOPEN and isinstance(evidence, str) and evidence.strip():
            return 'REOPEN_REVIEW'
        if status == 'VERIFIED' and r.get('result_ref'):
            return 'REUSE_VERIFIED_RESULT'
        if status == 'BLOCKED':
            return 'HOLD_UNTIL_NEW_EVIDENCE'
        return 'RESUME_UNFINISHED_ONLY'


def selftest():
    t = dict(module='PET', source_identity='synthetic:client', source_sha256='a'*64, operation='extract', scope='group:501', method_revision='r1')
    k = work_key(t)
    assert decide(t, []) == 'NEW_SCOPE_REVIEW'
    assert decide(t, [{'work_key': k, 'status':'VERIFIED', 'result_ref':'commit:test'}]) == 'REUSE_VERIFIED_RESULT'
    assert decide(t, [{'work_key': k, 'status':'BLOCKED'}]) == 'HOLD_UNTIL_NEW_EVIDENCE'
    assert decide(t, [{'work_key': k, 'status':'PARTIAL'}]) == 'RESUME_UNFINISHED_ONLY'
    assert decide(dict(t, reopen_reason='DECODER_FIX', reopen_evidence='test:regression'), [{'work_key': k, 'status':'VERIFIED', 'result_ref':'commit:test'}]) == 'REOPEN_REVIEW'
    assert decide(dict(t, reopen_reason='DECODER_FIX'), [{'work_key': k, 'status':'BLOCKED'}]) == 'HOLD_UNTIL_NEW_EVIDENCE'
    assert work_key(dict(t, module='NPC')) != k
    assert work_key(dict(t, source_sha256='b'*64)) != k
    assert work_key(dict(t, scope='group:502')) != k
    assert work_key(dict(t, method_revision='r2')) != k
    try:
        work_key(dict(t, source_sha256='unknown'))
    except ValueError:
        pass
    else:
        raise AssertionError('unverified source admitted')
    print('PASS: 11 synthetic checks; no historical evidence or migration claim')


if __name__ == '__main__':
    if sys.argv[1:] == ['--selftest']:
        selftest()
    else:
        task, ledger = (json.load(open(p, encoding='utf-8')) for p in sys.argv[1:3])
        print(json.dumps({'work_key': work_key(task), 'decision': decide(task, ledger)}, ensure_ascii=False))
