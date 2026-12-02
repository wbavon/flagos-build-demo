import copy
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from pipeline import digest, file_sha, seal, verify_gate, promote, POLICY, STAGES

class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/'wheel').write_bytes(b'actual-artifact-bytes')
        (self.root/'evidence').write_text('test result')
        self.art=seal({'profile':'metax','components':[{'commit':'a'*40}]},
                      [{'path':'wheel','sha256':file_sha(self.root/'wheel')}],'sha256:'+'b'*64)
        self.report={'artifact_set_id':self.art['artifact_set_id'],'profile':'metax',
                     'policy_id':digest(POLICY),'finished_at':dt.datetime.now(dt.timezone.utc).isoformat(),
                     'suites':{s:{'status':'passed','passed':1,'failed':0,'errors':0,'skipped':0,
                                  'evidence_path':'evidence','evidence_sha256':file_sha(self.root/'evidence')}
                               for s in POLICY['official']}}
    def test_all_stages_preserve_artifacts_and_are_idempotent(self):
        for stage in STAGES:
            promote(self.root,self.art,self.report,stage)
            promote(self.root,self.art,self.report,stage)
        rows=[json.loads(x) for x in (self.root/'promotions.jsonl').read_text().splitlines()]
        self.assertEqual(len(rows),4)
        self.assertEqual(len({r['image_config_id'] for r in rows}),1)
    def test_skip_stage_rejected(self):
        with self.assertRaises(ValueError): promote(self.root,self.art,self.report,'weekly')
    def test_wrong_candidate_or_profile_rejected(self):
        for key in ['artifact_set_id','profile','policy_id']:
            r=copy.deepcopy(self.report);r[key]='wrong'
            with self.assertRaises(ValueError): verify_gate(self.art,r,'daily')
    def test_missing_zero_skipped_failed_gate_rejected(self):
        for bad in [{},{'status':'passed','passed':0},{'status':'skipped','passed':1},
                    {'status':'passed','passed':1,'failed':1},{'status':'passed','passed':1,'skipped':1}]:
            r=copy.deepcopy(self.report);r['suites']['gpu']=bad
            with self.assertRaises(ValueError): verify_gate(self.art,r,'daily')
    def test_stale_report_rejected(self):
        r=copy.deepcopy(self.report);r['finished_at']='2000-01-01T00:00:00+00:00'
        with self.assertRaises(ValueError): verify_gate(self.art,r,'daily')
    def test_changed_artifact_set_rejected(self):
        self.art['profile']='changed'
        with self.assertRaises(ValueError): verify_gate(self.art,self.report,'ci')
    def test_tampered_wheel_rejected(self):
        (self.root/'wheel').write_bytes(b'tampered')
        with self.assertRaises(ValueError): promote(self.root,self.art,self.report,'ci')
    def test_tampered_evidence_rejected(self):
        (self.root/'evidence').write_text('tampered')
        with self.assertRaises(ValueError): promote(self.root,self.art,self.report,'ci')
    def test_floating_ref_rejected(self):
        with self.assertRaises(ValueError): seal({'profile':'metax','components':[{'commit':'main'}]},[],'sha256:'+'b'*64)

if __name__=='__main__': unittest.main()
