import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
import review_snapshot as s


class Snapshot(unittest.TestCase):
    def test_scope_and_history(self):
        def review(user):
            return dict(author=dict(login=user,__typename="User"),state="COMMENTED",
                        body="LGTM",comments=dict(totalCount=0),submittedAt="2026-12-18T01:00:00Z")
        def page(nodes):
            return dict(nodes=nodes,pageInfo=dict(hasNextPage=False))
        pr = dict(author=dict(login="me"),number=7,title="[Ready for Review] Example",
                  labels=page([]),isDraft=False,createdAt="2026-12-17T01:00:00Z",
                  state="OPEN",closedAt=None, timelineItems=page([]),
                  reviews=page([review(x) for x in ["me","audreina17","peer","peer"]]))
        row = s.record("demo",pr)
        self.assertEqual((len(row["rev"]),len(row["core"])),(2,1))
        self.assertEqual(row["rev"][0][1],"2026-12-17")
        self.assertNotIn("LGTM",json.dumps(row))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for day in [17,18,18]:
                s.save(root,[row],dt.datetime(2026,12,day))
            self.assertEqual(len(list((root/"daily").glob("*.json"))),2)
            self.assertEqual(json.loads((root/"daily/2026-12-17.json").read_text())["rows"][0]["reviewers"],1)
