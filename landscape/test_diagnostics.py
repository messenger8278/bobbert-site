import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
import diagnostics as d

class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name)/"diagnostics.jsonl"
        env=patch.dict(os.environ,{"LANDSCAPE_DIAGNOSTICS_FILE":str(self.path),"LANDSCAPE_DIAGNOSTICS_REPORT":"ip","GITHUB_RUN_ID":"123","GITHUB_RUN_ATTEMPT":"1"})
        env.start(); self.addCleanup(env.stop)

    def test_counts_and_secret_redaction(self):
        secret="super-secret-credential"
        d.emit("page","nsf","success","NSF_WINDOW",expected=222,received=212,start="2025-12-28",response=secret,token=secret,offset=0)
        try: raise d.DiagnosticError("NSF_COUNT_MISMATCH",expected=222,received=212,raw=secret)
        except Exception as exc: d.failure("nsf",exc,retained=12)
        try: raise ValueError(secret)
        except Exception as exc: d.failure("nih",exc)
        raw=self.path.read_text();self.assertNotIn(secret,raw)
        events=d.read_events(self.path)
        self.assertEqual(events[0]["facts"],{"expected":222,"received":212,"start":"2025-12-28","offset":0})
        self.assertEqual(events[1]["code"],"NSF_COUNT_MISMATCH")
        self.assertEqual(events[1]["facts"]["retained"],12)
        summary=d.digest(events)
        self.assertIn("Last response",summary);self.assertIn("expected=222",summary)
        self.assertIn("source/nsf",summary);self.assertNotIn(secret,summary)

    def test_transient_retry_and_permanent_failure(self):
        attempt=[]
        def fetch():
            attempt.append(1)
            if len(attempt)<3: raise HTTPError("https://secret.example?key=secret",503,"secret",{},None)
            return 42
        self.assertEqual(d.retry("nsf",fetch,sleep=lambda _:None),42)
        self.assertEqual(len(attempt),3)
        self.assertEqual([e["facts"]["http_status"] for e in d.read_events(self.path)],[503,503])
        err=HTTPError("secret",401,"secret",{},None)
        try:
            with self.assertRaises(HTTPError):
                d.retry("nsf",lambda:(_ for _ in ()).throw(err),sleep=lambda _:self.fail("credential failure retried"))
        finally: err.close()

    def test_stage_status_exit_code_and_fixture_isolation(self):
        self.assertEqual(d.run_stage("build",[sys.executable,"-c","raise SystemExit(7)"]),7)
        self.assertEqual(d.run_stage("ip-tests",[sys.executable,"-c","import os; assert 'LANDSCAPE_DIAGNOSTICS_FILE' not in os.environ"]),0)
        ev=d.read_events(self.path)
        self.assertEqual(ev[1]["status"],"failed");self.assertEqual(ev[1]["facts"]["exit_code"],7)
        self.assertEqual(ev[-1]["status"],"success")

    def test_caught_collector_failure_preserves_data_and_provenance(self):
        from ip_collect import collect
        def fail(_,__): raise d.DiagnosticError("NSF_DUPLICATE_OR_MISSING_ID",expected=30,unique=25)
        old={"nsf":{"records":[{"id":"fixture"}],"last_success":"2026-12-28"}}
        result=collect("2026-12-30",old,{"nsf":fail})
        self.assertEqual(result["nsf"]["records"],old["nsf"]["records"])
        event=next(e for e in d.read_events(self.path) if e["status"]=="failed")
        self.assertEqual(event["code"],"NSF_DUPLICATE_OR_MISSING_ID")
        self.assertEqual(event["facts"]["retained"],1)
        self.assertEqual(event["facts"]["last_success"],"2026-12-28")

if __name__=="__main__": unittest.main()
