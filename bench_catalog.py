"""Synthetic disk benchmark, temporary database only."""
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
import catalog_import as ci
import csv

SAMPLE=dict(zip(ci.FIELDS,["UY","Demo","Milk","1 L","","2025-01-01",200,"ml","418,4","kJ",5,20,0,
                           "https://example.invalid/test","synthetic only","B","2025-01-02"]))

def stream(start):
    for i in range(start,start+50000):
        yield dict(SAMPLE,market=tuple(ci.MARKETS)[i%8],name=f"Demo {i}")

if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"test.sqlite"
        db=ci.connect(path)
        for start in (0,50000,0):
            source=Path(tmp)/"batch.csv"
            with source.open("w",newline="",encoding="utf8") as f:
                writer=csv.DictWriter(f,fieldnames=ci.FIELDS)
                writer.writeheader()
                writer.writerows(stream(start))
            t=perf_counter()
            result=ci.ingest(db,ci.records(source))
            print(result,round(perf_counter()-t,3),flush=True)
            assert result["duplicate" if result["batch"]==3 else "accepted"]==50000
        count=lambda:db.execute("SELECT count(*) FROM current_candidates").fetchone()[0]
        assert count()==100000
        ci.undo(db,2)
        assert count()==50000
        print("rollback OK",path.stat().st_size)
        db.close()
