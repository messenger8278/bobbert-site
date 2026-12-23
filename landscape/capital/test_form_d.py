import tempfile
import unittest
from pathlib import Path
import zipfile
import form_d as d

class CollectorTest(unittest.TestCase):
    def test_discovery(self):
        p = d.Links()
        p.feed('<a href="/files/new/2026q3_d.zip">2026 Q3</a><a href="https://example.com/2025q4_d.zip">wrong</a>')
        self.assertEqual(set(p.urls), {"2026Q3"})
    def test_dollars_and_dates(self):
        self.assertIsNone(d.money("Indefinite"))
        self.assertIsNone(d.money(""))
        self.assertEqual(d.money("0"),0)
        self.assertEqual(d.filing_day("01-OCT-2025"),"2025-10-01")
    def test_parse_and_aggregate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("FORMDSUBMISSION.tsv","ACCESSIONNUMBER\tFILING_DATE\tSUBMISSIONTYPE\na\t01-OCT-2025\tD\nb\t02-OCT-2025\tD/A\nc\t01-OCT-2025\tD\n")
                z.writestr("ISSUERS.tsv","ACCESSIONNUMBER\tIS_PRIMARYISSUER_FLAG\tCIK\tENTITYNAME\tCITY\tSTATEORCOUNTRY\tZIPCODE\tSTREET1\na\tY\t1\tA\tROANOKE\tVA\t24011\t1 Main\nb\tY\t1\tA\tROANOKE\tVA\t24011\t1 Main\nc\tY\t2\tB\tRaleigh\tNC\t00000\t2 Main\n")
                z.writestr("OFFERING.tsv","ACCESSIONNUMBER\tINDUSTRYGROUPTYPE\tPREVIOUSACCESSIONNUMBER\tTOTALOFFERINGAMOUNT\tTOTALAMOUNTSOLD\na\tTechnology\t\t100\t25\nb\tTechnology\ta\t100\t90\nc\tTechnology\t\t100\t90\n")
            rows = list(d.read_archive(path))
            self.assertEqual(len(rows),2)
            audit = d.audit(rows,{"a":"51770"})
            self.assertEqual(audit["virginia"]["monthly"][0]["initial_reported_sold"],25)
            self.assertEqual(audit["virginia"]["amendments"],1)
            self.assertEqual(audit["county_unmatched"],1)
            self.assertEqual(audit["region2_reviewed_subset"]["new_notices"],1)
            self.assertIsNone(d.audit(rows,{})["region2_reviewed_subset"])

if __name__ == "__main__":
    unittest.main()
