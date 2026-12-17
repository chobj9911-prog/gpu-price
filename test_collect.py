import json
import os
import tempfile
import unittest
from datetime import datetime

import collect as c
c.SLEEP = 0

GPU = {"category1": "디지털/가전", "category2": "PC부품", "category3": "그래픽카드"}


def item(title, price, pid=None, ptype="1", **kw):
    d = dict(GPU, title=title, lprice=str(price), productId=pid or title, productType=ptype, mallName="몰", link="https://x")
    d.update(kw)
    return d


def m(name, **kw):
    return dict(name=name, **kw)


class Match(unittest.TestCase):
    def ok(self, model, title, want=True):
        self.assertEqual(c.matches(model, item(title, 1)), want, title)

    def test_variants(self):
        self.ok(m("RTX 5070"), "MSI 지포스 <b>RTX 5070</b> 벤투스 2X OC D7 12GB")
        self.ok(m("RTX 5070"), "ZOTAC RTX 5070 Ti SOLID 16GB", False)
        self.ok(m("RTX 5070"), "GIGABYTE RTX5070 WINDFORCE")
        self.ok(m("RTX 5070 Ti"), "ZOTAC RTX 5070 Ti SOLID 16GB")
        self.ok(m("RTX 5070 Ti"), "ZOTAC RTX 5070TI SOLID")
        self.ok(m("RTX 4070 Ti"), "RTX 4070 Ti SUPER 16GB", False)
        self.ok(m("RTX 4070 Ti SUPER"), "RTX 4070 Ti SUPER 16GB")
        self.ok(m("RTX 4080"), "RTX 4080 SUPER", False)
        self.ok(m("GTX 1660"), "GTX 1660 SUPER 6GB", False)
        self.ok(m("GTX 1660"), "GTX 1660S 6GB", False)
        self.ok(m("GTX 1660"), "GTX 1660 6GB")
        self.ok(m("RTX 2060"), "RTX 2060 SUPER", False)

    def test_memory(self):
        self.ok(m("RTX 5060 Ti 16GB", mem=16), "RTX 5060 Ti D7 16GB")
        self.ok(m("RTX 5060 Ti 16GB", mem=16), "RTX 5060 Ti D7 8GB", False)
        self.ok(m("RTX 5060 Ti 8GB", mem=8), "RTX 5060 Ti OC 8G")
        self.ok(m("GTX 1060 3GB", mem=3), "GTX 1060 D5 3GB")
        self.ok(m("GTX 1060 3GB", mem=3), "GTX 1060 D5 6GB", False)

    def test_excluded(self):
        self.ok(m("RTX 5090"), "에일리언웨어 RTX 5090 게이밍 노트북", False)
        self.ok(m("RTX 5090"), "9800X3D RTX5090 조립PC 본체", False)
        self.ok(m("RTX 5090"), "RTX 5090 쿨러 방열판 세트", False)
        self.ok(m("RTX 4090"), "RTX4090 기판제거 제품", False)
        self.assertFalse(c.matches(m("RTX 5090"), dict(item("RTX 5090 32GB", 1), category3="노트북")))


class Summary(unittest.TestCase):
    def test_cheapest_ten_and_outliers(self):
        items = [item(f"RTX 5070 카드{i}", 1_400_000 + i * 10_000) for i in range(15)]
        items += [item("RTX 5070 이상한 싼 것", 300_000), item("RTX 5070 Ti 끼워팔기", 2_000_000)]
        s = c.summarize(m("RTX 5070"), items)
        self.assertEqual(s["n"], 10)
        self.assertEqual(s["min"], 1_400_000)
        self.assertEqual(s["avg"], 1_445_000)
        self.assertEqual(s["found"], 15)
        self.assertFalse(s["used"])

    def test_none(self):
        self.assertIsNone(c.summarize(m("RTX 5070"), [item("RTX 5080", 1)]))


class Collect(unittest.TestCase):
    def test_end_to_end(self):
        tmp = tempfile.mkdtemp()
        old = c.DATA
        c.DATA = tmp
        models = json.load(open(os.path.join(c.ROOT, "models.json"), encoding="utf-8"))

        def fake(q, used):
            name = q.replace(" 그래픽카드", "")
            if name.startswith("GTX 10"):  # 구형은 새 제품이 없고 중고만 있다
                return [item(f"{name} 중고 {i}", 50_000 + i * 1000, ptype="5") for i in range(4)] if used else []
            if name == "RTX 2070":
                raise OSError("네트워크 오류")
            return [item(f"{name} 상품 {i}", 1_000_000 + i * 1000) for i in range(12)]

        try:
            c.collect(fake, datetime(2026, 12, 17, 9, tzinfo=c.KST))
            c.collect(fake, datetime(2026, 12, 18, 9, tzinfo=c.KST))
            latest = json.load(open(os.path.join(tmp, "latest.json"), encoding="utf-8"))
            hist = json.load(open(os.path.join(tmp, "history.json"), encoding="utf-8"))
        finally:
            c.DATA = old
        rows = {r["name"]: r for r in latest["models"]}
        self.assertEqual(len(rows), len(models))
        self.assertEqual(rows["RTX 5090"]["avg"], 1_004_500)
        self.assertTrue(rows["GTX 1080"]["used"])
        self.assertTrue(rows["RTX 2070"]["stale"])
        self.assertIsNone(rows["RTX 2070"]["avg"])
        self.assertEqual(hist["dates"], ["2026-12-17", "2026-12-18"])
        self.assertEqual(len(hist["avg"]["RTX 5090"]), 2)


if __name__ == "__main__":
    unittest.main()
