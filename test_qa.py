import unittest

from indexer import build, rows
from qa import ask


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stats = build()

    def test_dragon_king(self):
        title = "东面的袁术（东海龙王袁术）"
        self.assertIn(title, [r["title"] for r in ask("袁术")["results"]])
        for query in ("东海龙王", "东海龙王机制", "袁术为什么是东海龙王？"):
            results = ask(query)["results"]
            theory = results[0]
            self.assertEqual(theory["model"], "DragonKing.Laws")
            self.assertEqual({q[0] for q in theory["quotes"]}, {"029", "031", "033"})
            self.assertEqual(theory["scenes"][0]["ep"], "029")
            self.assertIn(title, [r["title"] for r in results])
            item = ask(query, "梗")["results"][0]
            self.assertEqual(item["title"], title)
            self.assertEqual(item["original"][0], "029")
            self.assertTrue(any(r[0] == "033" and "虾兵蟹将" in r[2] for r in item["reuses"]))
        self.assertEqual(ask("东海帝王")["results"][0]["original"][0], "066")

    def test_mangdang(self):
        for q, first in [("为什么从长安到洛阳必须经过芒砀山？", "Mangdang.between"),
                         ("芒砀山怎么跑到徐州了？", "Mangdang.Relocation")]:
            items = ask(q)["results"]
            self.assertEqual(items[0]["model"], first)
            self.assertEqual({item["model"] for item in items[:2]},
                             {"Mangdang.between", "Mangdang.Relocation"})

    def test_geography(self):
        for q, model in [
            ("袁绍为什么忽近忽远？", "Locations.invitations"),
            ("武都是中立城池吗", "Geography.wuduCompatible"),
            ("汉中到底有多大", "Geography.Hanzhong"),
            ("张飞的无敌领域有多大", "Fields.ancientCity"),
            ("夷陵的空间结界", "Regions.Barrier"),
            ("长安传送门哪一期解锁", "Portals.unlock"),
            ("荆州的传送门迁到樊城了吗", "Portals.fanHub"),
            ("国道怎么刷新窃听角色", "Network.Multiplicity"),
        ]:
            with self.subTest(q=q):
                self.assertEqual(ask(q)["results"][0]["model"], model)

    def test_geographic_settings(self):
        for question, model, ep in [
            ("新三的许都在哪个州？", "Districts.xuchang", "053"),
            ("汝南郡到底在豫州还是冀州？", "Districts.runan", "090"),
            ("袁术攻徐州为什么必须先打小沛？", "Districts.Approach", "048"),
            ("小沛属不属于徐州？", "Districts.membership", "044"),
            ("双重罗生门是什么？", "Districts.doubleGate", "053"),
            ("西川到底有多少郡？", "Counties.westCount", "102"),
            ("潼关在渭水哪一边？", "Itineraries.Sketch", "186"),
            ("街亭为什么忽近忽远？", "Itineraries.Jieting", "263"),
            ("陶商的行军速度是多少？", "Marches.tao", "032"),
            ("关平星夜走了多少里？", "Marches.guanPing", "200"),
            ("徐州打了几天外界过了多久？", "ClockCases.duel", "071"),
            ("徐州城内时间慢几百倍？", "LocalTime.slowXu", "034"),
            ("葭萌关传信要多久？", "Timelines.dispatch", "203"),
            ("葭萌关一天有多久？", "LocalTime.dayForMonth", "203"),
            ("樊城时间流速如何？", "LocalTime.fancheng", "218"),
            ("江东时间线后移几年？", "Echoes.early", "110"),
            ("诸葛亮北伐了几年？", "Timelines.north", "280"),
            ("孙乾跟了刘备多少年？", "Timelines.service", "232"),
            ("西凉到许昌的行军速度是多少？", "Itineraries.west", "185"),
            ("关羽不是天下无敌吗？", "Itineraries.jing", "222"),
        ]:
            with self.subTest(question=question):
                item = ask(question)["results"][0]
                self.assertEqual(item["model"], model)
                self.assertIn(ep, {q[0] for q in item["quotes"]})
                self.assertTrue(item["scenes"] and item["answer"])

    def test_all_theories(self):
        self.assertEqual(self.stats["理论"], 189)
        self.assertEqual(self.stats["scenes"], 310)
        for title, model, proof, _ in rows("theories/models.tsv"):
            with self.subTest(title=title):
                doc = ask(title, "理论")["results"][0]
                self.assertEqual((doc["title"], doc["model"], doc["proof"]), (title, model, proof))
                self.assertTrue(doc["quotes"] and doc["scenes"])
                for scene in doc["scenes"]:
                    self.assertTrue(scene["details"])
                    self.assertIn("?t=",scene["video"])

    def test_questions(self):
        for q, part in [
            ("文关羽和武关羽分别是谁？","武关羽指周仓"),
            ("唐小虎什么时候转正的？","蒋钦"),
            ("曹操的十六字兵法是什么？","败兵必哀"),
            ("哪些人物具有窃听能力？","吴国太"),
            ("哪些场景出现过日行五百里的行军记录？","一天一夜"),
            ("折棒什么时候第一次提出传送门理论？","010"),
            ("国道传送门最早在哪一期？","127"),
            ("小沛为什么环徐州运动？","第 44 期"),
            ("是啊，吃什么？","袁术")]:
            with self.subTest(q=q):
                self.assertIn(part, ask(q)["results"][0]["answer"])

    def test_casting(self):
        self.assertFalse(ask("孙乾是不是还兼职过诸葛亮？")["results"])
        self.assertEqual(ask("孙乾演过黄忠吗")["results"][0]["scenes"][0]["ep"],"151")

    def test_tracks(self):
        for track, term in [("原片","打开南城门"),("折棒","传送门")]:
            data = ask(term, track)
            self.assertGreater(data["count"],0)
            for hit in data["hits"]:
                self.assertEqual(hit[-1],track)
                self.assertIn(term,hit[2])
        self.assertEqual(ask("唐小虎","人物")["results"][0]["kind"],"人物")
        self.assertFalse(ask("紫色火星人的首次登月仪式")["results"])
