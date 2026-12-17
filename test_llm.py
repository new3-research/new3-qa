import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from urllib.error import HTTPError

from backend.llm.client import Client
from backend.llm.config import load
from backend.qa.pipeline import answer
from indexer import DB, build

PLAN = {"entities":["关羽"],"keywords":["文关羽"],"sources":["理论"]}
QUESTION = "关二爷怎么老是换人？"


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not DB.exists():
            build()

    def test_config(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/".env"
            self.assertIsNone(load(path,{}))
            path.write_text("LLM_ENABLED=true\nLLM_BASE_URL=http://localhost:11434/v1\nLLM_MODEL=a\n")
            self.assertEqual(load(path,{"LLM_ANSWER_MODEL":"b"}).answer,"b")
            self.assertIsNone(load(path,{"LLM_ENABLED":"false"}))
            with self.assertRaises(ValueError):
                load(path,{"LLM_BASE_URL":"http://external.invalid/v1","LLM_API_KEY":"secret"})

    def test_two_calls(self):
        cfg = load(Path("unused.env"),dict(LLM_ENABLED="true",LLM_BASE_URL="https://example.invalid/v1",
                   LLM_API_KEY="test-secret",LLM_INTENT_MODEL="small",LLM_ANSWER_MODEL="large"))
        client = Client(cfg)
        client.http = Mock()
        calls = []

        def reply(req,timeout):
            self.assertEqual(req.full_url,"https://example.invalid/v1/chat/completions")
            self.assertEqual(req.get_header("Authorization"),"Bearer test-secret")
            body = json.loads(req.data)
            calls.append(body["model"])
            payload = json.loads(body["messages"][1]["content"])
            self.assertEqual(len(payload["history"]),3)
            if len(calls)==1:
                response = PLAN
            else:
                ref = next(k for k,v in payload["evidence"].items() if "文关羽孙乾" in v["text"])
                response = {"claims":[{"text":"文关羽指孙乾。","refs":[ref]}]}
            from io import BytesIO
            return BytesIO(json.dumps({"choices":[{"message":{"content":json.dumps(response)}}]}).encode())

        client.http.open.side_effect = reply
        out = answer(QUESTION,["甲","乙","丙","丁"],client)
        self.assertEqual(calls,["small","large"])
        self.assertTrue(out["claims"][0]["citations"][0]["url"].startswith("https://www.bilibili.com/"))
        self.assertNotIn("test-secret",json.dumps(out))

    def test_reject_bad_answers(self):
        for response in [
            {"claims":[]}, {"claims":[{"text":"未标注","refs":[]}]},
            {"claims":[{"text":"乱引","refs":["E99999"]}]},
            {"claims":[{"text":"https://example.invalid","refs":["E1"]}]},
            {"claims":[{"text":"错引","refs":["E1","E99999"]}]},
            "malformed", None]:
            model = Mock()
            model.complete.side_effect=[PLAN,response]
            out=answer("文关羽是谁",[],model)
            self.assertEqual(out["engine"],"local")
            self.assertNotIn("claims",out)
            self.assertTrue(out["results"])

    def test_disabled_and_failure(self):
        self.assertEqual(answer("小沛",[],None)["engine"],"local")
        for err in (TimeoutError(),HTTPError("invalid",429,"secret",{},None),ValueError()):
            model=Mock()
            model.complete.side_effect=err
            out=answer("小沛",[],model)
            self.assertEqual(out["engine"],"local")
            self.assertNotIn("secret",str(out))

    def test_no_evidence(self):
        model=Mock()
        model.complete.return_value={"entities":[],"keywords":[],"sources":["理论"]}
        out=answer("尚未发现的外星剧情记录",[],model)
        self.assertEqual(model.complete.call_count,1)
        self.assertEqual(out["engine"],"local")
