import unittest
from geocode import inputs,parse
from form_d import classify
class TestGeo(unittest.TestCase):
    def test_dedup_exact(self):
        row={"street":"1 Main","city":"Roanoke","zip":"24011","state":"VA"}
        data,refs=inputs([dict(row,accession="a"),dict(row,accession="b"),dict(row,street="2 Main",accession="c")])
        self.assertEqual(len(refs),2)
        result,status=parse(b'1,address,Match,Exact,matched,coords,tid,L,51,770,tract,block\n2,address,Match,Non_Exact,matched,coords,tid,L,51,161,tract,block\n',refs)
        self.assertEqual(result,{"a":"51770","b":"51770"})
        with self.assertRaises(ValueError):
            parse(b'1,address,No_Match\n',refs)
    def test_real_estate_codes(self):
        for s in ("Commercial","Residential","Other Real Estate","REITS and Finance"):
            self.assertEqual(classify({"INDUSTRYGROUPTYPE":s}),"real_estate")
        self.assertEqual(classify({"INDUSTRYGROUPTYPE":"Commercial Banking"}),"other_issuer")
