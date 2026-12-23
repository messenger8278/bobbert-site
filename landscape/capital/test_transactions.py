import unittest
from transactions import rank

def row(n,form="D",previous="",sold=100,day="2025-01-01",category="other_issuer",cik="42"):
    return dict(accession=f"0000000042-25-{n:06d}",form=form,previous=previous,amount_sold=sold,offering_amount=500,filed=day,category=category,
                cik=cik,entity="Test Company",sector="Other Technology",city="ROANOKE")

class TransactionsTests(unittest.TestCase):
    def test_linked_amendment_uses_latest_not_sum(self):
        a=row(1); b=row(2,"D/A",a["accession"],200,"2025-02-01"); c=row(3,"D/A",b["accession"],250,"2025-03-01")
        other=row(4,sold=80)
        result=rank([a,b,c,other],{c["accession"]:"51770"},{c["accession"]:{"securities":["Equity"],"investors":8}})
        self.assertEqual([x["sold"] for x in result["va"]],[250,80])
        self.assertEqual(result["region"][0]["investors"],8)
        self.assertEqual(result["region"][0]["initial_date"],a["filed"])
        self.assertEqual(result["region_eligible"],1)
    def test_orphans_and_conflicting_branches_not_ranked(self):
        a=row(1); b=row(2,"D/A",a["accession"],200,"2025-02-01"); c=row(3,"D/A",a["accession"],250,"2025-03-01")
        orphan=row(4,"D/A","0000000042-24-000001",500,"2025-04-01")
        fund=row(5,category="investment_fund")
        real=row(6,category="real_estate")
        unspecified=row(7,category="unspecified")
        result=rank([a,b,c,orphan,fund,real,unspecified],{}, {})
        self.assertEqual(result["va"],[])
        self.assertEqual(result["unresolved_amendments"],1)
        self.assertEqual(result["ambiguous_chains"],1)
