import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from regional_runner import run_regional


class RegionalRunnerTests(unittest.TestCase):
    def test_authentication_failure_stops_before_next_region_and_keeps_checkpoint(self):
        self.exercise(auth=True)

    def test_region_failure_continues_others_and_resume_skips_completed_regions(self):
        self.exercise(auth=False)

    def exercise(self,auth):
        regions=['ap-singapore-1','us-ashburn-1']
        reader=NS(account_hash='0'*64,regions=[{'region':r,'status':'READY'} for r in regions],
                  compartments=[],home_region=regions[0],operations=[],discover=lambda:None)
        statuses={r:'not_queried' for r in regions};calls=[];retry=False
        def matrix():
            return [{'region':r,'status':statuses[r],'snapshot_available':statuses[r]=='data','rows':1 if statuses[r]=='data' else None,
                     'verified':1 if statuses[r]=='data' else None,'collected_at':'2026-01-01T00:00:00Z' if statuses[r]=='data' else None,
                     'last_attempt_status':'passed' if statuses[r]=='data' else 'failed' if statuses[r]=='denied' else None} for r in regions]
        def backend(python,workspace,command,*args):
            if command=='regional-account':return {'account_hash':reader.account_hash}
            if command=='regional-prepare':return {'modules':{'inventory':{'coverage':matrix(),'available_regions':[]}}}
            if command=='regional-start':return {'recorded':True}
            if command=='regional-failure':statuses[str(args[args.index('--region')+1])]='denied';return {'recorded':True}
            if command=='regional-import':
                region=Path(args[-1]).name;statuses[region]='data';return {'status':'imported','published':True,'rows':1}
            if command=='regional-publish':return {'published':True,'coverage':matrix()}
            raise AssertionError(command)
        def collect(current,folder,selected,discover=True):
            region=selected[0];calls.append(region)
            if region==regions[0] and not retry:
                error=Exception('PRIVATE_ERROR_BODY');error.status=401 if auth else 403;error.code='NotAuthenticated' if auth else 'NotAuthorized';raise error
            return {'capture':str(folder/region),'status':'captured'}
        with tempfile.TemporaryDirectory() as directory,patch('regional_runner.backend',side_effect=backend),patch('regional_runner.OCIReader',return_value=NS(account_hash=reader.account_hash)),patch.dict('regional_runner.COLLECTORS',{'inventory':collect}):
            root=Path(directory)
            result=run_regional(reader,root/'config','LAB',root/'python',root/'store',modules=['inventory'],refresh=True)
            self.assertEqual(result['status'],'authentication_required' if auth else 'completed_with_failures')
            self.assertEqual(calls,[regions[0]] if auth else regions)
            checkpoint=Path(result['report'])
            self.assertTrue(checkpoint.is_file())
            self.assertNotIn('PRIVATE_ERROR_BODY',checkpoint.read_text())
            if not auth:
                retry=True;calls.clear()
                result=run_regional(reader,root/'config','LAB',root/'python',root/'store',resume=checkpoint)
                self.assertEqual(calls,[regions[0]])
                self.assertEqual(result['status'],'completed')
