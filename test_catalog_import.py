import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from bench_catalog import SAMPLE
import catalog_import as ci


class Catalog(unittest.TestCase):
    def setUp(self):
        self.db=ci.connect(":memory:")
        self.addCleanup(self.db.close)

    def current(self):
        return self.db.execute("SELECT version,normalized FROM current_candidates").fetchall()

    def test_quarantine(self):
        faults=[dict(gtin="4006381333932"),dict(gtin="1234567890123"),
                dict(grade="D"),dict(license="pending"),dict(source=""),
                dict(protein=None),dict(energy="NaN"),dict(base=0),dict(unit="kg"),
                dict(energy=900),dict(version="2028-01-01"),dict(market="XX")]
        r=ci.ingest(self.db,[dict(SAMPLE,**f) for f in faults]+[SAMPLE])
        self.assertEqual(r["quarantine"],len(faults))
        data=json.loads(self.current()[0][1])
        self.assertEqual((data["kcal"],data["protein"],data["unit"]),(50,2.5,"ml"))

    def test_version(self):
        a=dict(SAMPLE,gtin="4006381333931")
        b=dict(a,gtin="04006381333931",brand=" DEMO  ",energy=100,energy_unit="kcal")
        stats=ci.ingest(self.db,[a,b,dict(a,market="AR"),dict(a,energy=420)])
        self.assertEqual(stats,dict(batch=1,accepted=2,duplicate=1,quarantine=1))
        ci.ingest(self.db,[dict(a,version="2025-01-02",energy=420)])
        self.assertIn("2025-01-02",dict(self.current()))
        ci.undo(self.db,2)
        self.assertEqual([r[0] for r in self.current()],["2025-01-01"]*2)
        with self.assertRaises(ValueError):
            ci.undo(self.db,2)

    def test_normalization(self):
        result=ci.ingest(self.db,[SAMPLE,dict(SAMPLE,name=" ＭＩＬＫ "),dict(SAMPLE,pack="2 L")])
        self.assertEqual(result["duplicate"],1)
        self.assertEqual(len(self.current()),2)

    def test_abort(self):
        def stream():
            yield SAMPLE
            raise OSError("read failed")
        with self.assertRaises(OSError):
            ci.ingest(self.db,stream())
        self.assertFalse(self.current())
        self.assertEqual(self.db.execute("SELECT count(*) FROM batches").fetchone()[0],0)

    def test_files(self):
        with TemporaryDirectory() as tmp:
            for ext in ("json","jsonl","csv"):
                p=Path(tmp)/("demo."+ext)
                if ext=="csv":
                    with p.open("w",newline="") as f:
                        w=csv.DictWriter(f,fieldnames=ci.FIELDS)
                        w.writeheader()
                        w.writerow(SAMPLE)
                else:
                    p.write_text(json.dumps([SAMPLE] if ext=="json" else SAMPLE))
                self.assertEqual(ci.ingest(self.db,ci.records(p))["quarantine"],0)
            self.assertEqual(len(self.current()),1)

    def test_excel(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("optional openpyxl")
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"demo.xlsx"
            book=openpyxl.Workbook()
            book.active.append(ci.FIELDS)
            book.active.append(list(SAMPLE.values()))
            book.save(p)
            self.assertEqual(ci.ingest(self.db,ci.records(p))["accepted"],1)
