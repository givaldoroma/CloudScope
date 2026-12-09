import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from inventory_reader import ROOT, collect_inventory


class InventoryReaderTests(unittest.TestCase):
    def reader(self, search_failure=False, get_failure=False, repeat=False):
        search_kind, compute_kind, storage_kind = object(), object(), object()
        item = NS(identifier='ocid1.instance.oc1..ficticio', resource_type='Instance', display_name='demo-vm',
                  compartment_id='demo-compartment', lifecycle_state='RUNNING', availability_domain='DEMO:AD-1', time_created='2026-01-01T00:00:00Z')
        self.calls = []
        def search(details, **options):
            self.calls.append(('SearchResources', details, options))
            if search_failure:
                error = Exception('FAKE_TOKEN_DO_NOT_PERSIST')
                error.status, error.code = 403, 'NotAuthorized'
                raise error
            return NS(data=NS(items=[item]), headers={'opc-next-page': 'repeated'} if repeat else {})
        def get(identifier):
            self.calls.append(('GetInstance', identifier))
            if get_failure:
                raise PermissionError('FAKE_PRIVATE_DATA')
            return NS(data=NS(id=identifier, display_name='demo-vm-confirmada', lifecycle_state='STOPPED',
                compartment_id='demo-compartment', availability_domain='DEMO:AD-1', time_created='2026-01-01T00:00:00Z',
                shape='VM.Standard.E4.Flex', shape_config=NS(ocpus=2, memory_in_gbs=16),
                metadata={'user_data':'FAKE_PRIVATE_DATA'}, defined_tags={'password':'FAKE_PRIVATE_DATA'}))
        def client(kind, region):
            if kind is search_kind: return NS(search_resources=search)
            if kind is compute_kind: return NS(get_instance=get)
            if kind is storage_kind: return NS()
            raise AssertionError('Cliente não autorizado')
        reader = NS(home_region='sa-saopaulo-1', regions=[{'region':'sa-saopaulo-1','status':'READY'}],
            compartments=[{'id':'demo-compartment','name':'Demonstração'}], operations=[], account_hash='0'*64,
            oci=NS(__version__='ficticio',resource_search=NS(ResourceSearchClient=search_kind,
                models=NS(StructuredSearchDetails=lambda **kw:kw)),core=NS(ComputeClient=compute_kind,BlockstorageClient=storage_kind)),
            discover=lambda:None, client=client)
        return reader

    def test_search_and_get_only_whitelisted_metadata_without_user_data(self):
        reader = self.reader()
        with tempfile.TemporaryDirectory() as directory:
            result = collect_inventory(reader, Path(directory))
            folder = Path(result['capture'])
            rows = json.loads((folder/'resources.json').read_text(encoding='utf-8'))
            self.assertEqual(rows[0]['state'], 'STOPPED')
            self.assertEqual(rows[0]['ocpus'], '2')
            self.assertEqual(rows[0]['detail_status'], 'passed')
            self.assertNotIn('FAKE_PRIVATE_DATA', (folder/'resources.json').read_text())
            self.assertEqual(self.calls[0][1]['query'],'query instance, volume, bootvolume resources')

    def test_get_failure_is_not_zero_resources_or_confirmed_detail(self):
        reader = self.reader(get_failure=True)
        with tempfile.TemporaryDirectory() as directory:
            result = collect_inventory(reader,Path(directory))
            folder = Path(result['capture'])
            row = json.loads((folder/'resources.json').read_text(encoding='utf-8'))[0]
            self.assertEqual(row['source'],'OCI_RESOURCE_SEARCH')
            self.assertEqual(row['detail_status'],'failed')
            self.assertIsNone(row['ocpus'])
            self.assertNotIn('FAKE_PRIVATE_DATA',(folder/'capture.json').read_text())

    def test_denied_search_and_repeated_pagination_are_diagnostic_only(self):
        for options in ({'search_failure':True},{'repeat':True}):
            with self.subTest(options=options), tempfile.TemporaryDirectory() as directory:
                result = collect_inventory(self.reader(**options),Path(directory))
                self.assertEqual(result['status'],'diagnostic_only')
                folder = Path(result['capture'])
                meta = json.loads((folder/'capture.json').read_text())
                self.assertFalse(meta['search_complete'])
                self.assertEqual(result['rows'],0)
                self.assertNotIn('FAKE_TOKEN',(folder/'capture.json').read_text())

    def test_unknown_region_and_public_output_are_rejected_before_resource_queries(self):
        reader = self.reader()
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError,'READY'):
            collect_inventory(reader,Path(directory),['invalid-region-1'])
        with self.assertRaisesRegex(ValueError,'arquivos públicos'):
            collect_inventory(reader,ROOT/'frontend/public/private-inventory')
        self.assertEqual(self.calls,[])
