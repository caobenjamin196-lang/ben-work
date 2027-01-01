import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

from fastapi.testclient import TestClient
from agent_api import configured


class Revocation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.path = root / "private.json"
        self.path.write_text("[]")
        grants = {}

        def issue(agent, scopes):
            token = uuid.uuid4().hex
            digest = hashlib.sha256(token.encode()).hexdigest()
            grants[digest] = dict(uid="demo", agent=agent, scopes=scopes,
                                  expires="2099-01-01T00:00:00+00:00")
            return digest, {"Authorization": "Bearer " + token}

        self.digest, self.a = issue("first", ["summary:read", "exercise:write", "entries:undo"])
        _, self.b = issue("second", ["summary:read"])
        with patch.dict(os.environ, AGENT_STORE="demo", AGENT_GRANTS=json.dumps(grants),
                        AGENT_REVOKED_FILE=str(self.path), AGENT_DEMO_DB=str(root / "demo.db")):
            self.client = TestClient(configured())
        day = dt.date.today().isoformat()
        self.url = "/v1/summary/" + day
        self.event = dict(day=day, request_id=str(uuid.uuid4()), activity="walk", burned=60)

    def test_live_revoke(self):
        post = self.client.post
        self.assertEqual(post("/v1/exercise", headers=self.a, json=self.event).status_code, 200)
        tmp = self.path.with_suffix(".new")
        tmp.write_text(json.dumps([self.digest]))
        tmp.replace(self.path)
        self.assertEqual(self.client.get(self.url, headers=self.a).status_code, 401)
        new = dict(self.event, request_id=str(uuid.uuid4()))
        self.assertEqual(post("/v1/exercise", headers=self.a, json=new).status_code, 401)
        edit = dict(request_id=self.event["request_id"], expected_version=1, replacement=None)
        self.assertEqual(post("/v1/revise", headers=self.a, json=edit).status_code, 401)
        self.assertEqual(post("/v1/exercise", headers=self.b, json=new).status_code, 403)
        self.assertEqual(self.client.get(self.url, headers=self.b).json()["burned"], 60)

    def test_bad_config(self):
        self.path.unlink()
        for raw in (None, b"", b"{}", b"[123]", b'["x"]', b"[]" + b" "*65535, bytes([255])):
            if raw is not None:
                self.path.write_bytes(raw)
            r = self.client.get(self.url, headers=self.a)
            self.assertEqual(r.status_code, 503)
            self.assertEqual(r.json(), {"detail": "Authorization unavailable"})
        self.path.write_text("[]")
        self.assertEqual(self.client.get(self.url, headers=self.a).status_code, 200)
