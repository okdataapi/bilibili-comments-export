"""Runs bilibili_comments.py against a local mock of the okdata API. No network, no real key, no cost."""
from __future__ import annotations

import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
os.environ["NO_PROXY"] = "*"

import bilibili_comments as tool  # noqa: E402
from mock_okdata import TEST_KEY, MockOkdata, error, ok  # noqa: E402

VID = "BV1xNm2zGEAD"
MISSING = "BV1aaaaaaaaa"


def comment(i: int, replies: int = 0) -> dict:
    return {"id": f"c{i}", "post_id": VID, "parent_id": None, "text": f"=好看 {i}", "likes": i, "replies": replies,
            "published_at": "2026-12-17T16:30:00Z", "author": {"id": f"{1000 + i}", "name": f"昵称{i}"}, "ip_location": "广东"}


def reply(i: int, parent: str) -> dict:
    return {"id": f"r{i}", "post_id": VID, "parent_id": parent, "text": f"回复 @昵称1 ：同意 {i}", "likes": 0, "replies": None,
            "published_at": "2026-12-17T17:00:00Z", "author": {"id": f"{2000 + i}", "name": f"回复者{i}"}, "ip_location": None}


class BilibiliCommentsTest(unittest.TestCase):
    def setUp(self) -> None:
        pages = {None: ok("c", items=[comment(1, replies=2), comment(2)], next_cursor="p2"),
                 "p2": ok("c", items=[comment(3)], next_cursor="p3"), "p3": ok("c", items=[comment(4)])}
        self.api = MockOkdata({
            "/v1/bilibili/list/video_comments": lambda q: (404, error("not_found", charged=True, amount="0.0025"))
            if q["id"] == MISSING else (200, pages[q.get("cursor")]),
            "/v1/bilibili/list/comment_replies": lambda q: (200, ok("r", items=[reply(1, q["id"]), reply(2, q["id"])])),
            "/v1/bilibili/get/video": lambda q: (200, ok("v", item={"id": VID})),
        }, prices={"bilibili.list.video_comments": "0.0025", "bilibili.list.comment_replies": "0.0025", "bilibili.get.video": "0.0025"})
        tool.API = self.api.url
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.api.close()
        self.tmp.cleanup()

    def run_tool(self, *argv: str, key: str = TEST_KEY) -> tuple:
        os.environ["OKDATA_API_KEY"] = key
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = tool.main([*argv, "--out", str(self.out)])
        return code, err.getvalue()

    def rows(self, name: str = VID) -> list:
        with open(self.out / f"{name}.csv", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def test_link_pages_and_csv(self) -> None:
        code, log = self.run_tool(f"https://www.bilibili.com/video/{VID}/?spm_id_from=333.1007&p=2", "--pages", "2")
        self.assertEqual(code, 0, log)
        rows = self.rows()
        self.assertEqual([r["comment_id"] for r in rows], ["c1", "c2", "c3"])  # stopped after 2 pages
        self.assertEqual(rows[0]["published_at_beijing"], "2026-12-18 00:30:00")
        self.assertEqual(rows[0]["text"], "'=好看 1")  # formula-looking text is defused for Excel
        self.assertEqual([r["query"].get("cursor") for r in self.api.paid()], [None, "p2"])
        self.assertEqual({r["query"]["sort"] for r in self.api.paid()}, {"hot"})
        self.assertTrue(all(len(r["headers"]["idempotency-key"]) == 36 for r in self.api.paid()))
        self.assertEqual(len({r["headers"]["idempotency-key"] for r in self.api.paid()}), 2)
        self.assertIn("共扣费 $0.005", log)
        self.assertTrue((self.out / f"{VID}.csv").read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_repeated_comments_are_dropped_and_a_page_of_repeats_stops_paging(self) -> None:
        pages = {None: ok("c", items=[comment(1), comment(2)], next_cursor="p2"),
                 "p2": ok("c", items=[comment(2), comment(3)], next_cursor="p3"),
                 "p3": ok("c", items=[comment(1), comment(3)], next_cursor="p4")}
        self.api.routes["/v1/bilibili/list/video_comments"] = lambda q: (200, pages[q.get("cursor")])
        code, log = self.run_tool(VID, "--pages", "5")
        self.assertEqual(code, 0, log)
        self.assertEqual([r["comment_id"] for r in self.rows()], ["c1", "c2", "c3"])
        self.assertEqual(len(self.api.paid()), 3)  # page 3 brought nothing new, so no page 4
        self.assertIn("1 条和前面重复", log)

    def test_share_text_is_resolved_once(self) -> None:
        share = "【《复联5》无剧透点评！哈哈！-哔哩哔哩】 https://b23.tv/AbC123x"
        code, log = self.run_tool(share, "--pages", "1", "--sort", "latest")
        self.assertEqual(code, 0, log)
        first = self.api.paid()[0]
        self.assertEqual(first["path"], "/v1/bilibili/get/video")
        self.assertEqual(first["query"]["url"], "https://b23.tv/AbC123x")
        self.assertEqual(self.api.paid()[1]["query"]["sort"], "latest")
        self.assertIn("1 次短链解析", log)

    def test_replies_follow_their_comment(self) -> None:
        code, log = self.run_tool(VID, "--pages", "1", "--replies", "--json")
        self.assertEqual(code, 0, log)
        rows = self.rows()
        self.assertEqual([(r["type"], r["comment_id"], r["reply_to"]) for r in rows],
                         [("comment", "c1", ""), ("reply", "r1", "c1"), ("reply", "r2", "c1"), ("comment", "c2", "")])
        replies = [r for r in self.api.paid() if r["path"].endswith("comment_replies")]
        self.assertEqual([(r["query"]["id"], r["query"]["post_id"]) for r in replies], [("c1", VID)])  # c2 has no replies
        lines = (self.out / f"{VID}.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(json.loads(lines[1])["type"], "reply")

    def test_reply_threads_caps_reply_calls(self) -> None:
        code, log = self.run_tool(VID, "--pages", "2", "--replies", "--reply-threads", "0")
        self.assertEqual(code, 0, log)
        self.assertFalse([r for r in self.api.paid() if r["path"].endswith("comment_replies")])

    def test_xlsx_keeps_text_as_text(self) -> None:
        try:
            from openpyxl import load_workbook
        except ImportError:
            self.skipTest("openpyxl is not installed")
        code, log = self.run_tool(VID, "--pages", "1", "--xlsx")
        self.assertEqual(code, 0, log)
        ws = load_workbook(self.out / f"{VID}.xlsx").active
        self.assertEqual(ws["G2"].value, "=好看 1")
        self.assertEqual(ws["G2"].data_type, "s")

    def test_hide_names(self) -> None:
        code, _ = self.run_tool(VID, "--pages", "1", "--replies", "--hide-names")
        self.assertEqual(code, 0)
        rows = self.rows()
        self.assertEqual([r["author_name"] for r in rows], ["用户1", "用户2", "用户3", "用户4"])
        self.assertTrue(all(r["author_id"] == "" for r in rows))
        self.assertEqual(rows[1]["text"], "回复 @某用户 ：同意 1")

    def test_no_key_and_dry_run_call_nothing_paid(self) -> None:
        code, log = self.run_tool(VID, key="")
        self.assertEqual(code, 2)
        self.assertIn("新 key 自带 $0.20 试用额度", log)
        self.assertIn("src=gh-bilibili-comments-export", log)
        code, log = self.run_tool(VID, "--pages", "3", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("最多 $0.0075", log)
        code, log = self.run_tool(VID, "--pages", "2", "--replies", "--reply-threads", "3", "--dry-run")
        self.assertIn("最多 $0.0125", log)
        self.assertEqual(self.api.paid(), [])

    def test_dry_run_over_budget_says_so(self) -> None:
        code, log = self.run_tool(VID, "--pages", "20", "--dry-run", "--budget", "0.01")
        self.assertEqual(code, 3, log)
        self.assertIn("超过了 --budget $0.01", log)
        code, log = self.run_tool(VID, "--pages", "20", "--budget", "0.01", key="")
        self.assertEqual(code, 2, log)
        self.assertIn("超过了 --budget $0.01", log)
        self.assertEqual(self.api.paid(), [])

    def test_bad_video_is_skipped_and_budget_stops_cleanly(self) -> None:
        code, log = self.run_tool(MISSING, VID, "--pages", "1")
        self.assertEqual(code, 0, log)
        self.assertIn("跳过：not_found", log)
        self.assertEqual(len(self.rows()), 2)
        code, log = self.run_tool(VID, "--all", "--budget", "0.004")  # room for one page only
        self.assertEqual(code, 0, log)
        self.assertIn("budget_reached", log)
        self.assertEqual([r["comment_id"] for r in self.rows()], ["c1", "c2"])

    def test_over_budget_plan_is_refused(self) -> None:
        code, log = self.run_tool(VID, "--pages", "1000")
        self.assertEqual(code, 3)
        self.assertEqual(self.api.paid(), [])

    def test_key_from_env_file(self) -> None:
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        try:
            Path(".env").write_text(f"OKDATA_API_KEY={TEST_KEY}\n", encoding="utf-8")
            code, log = self.run_tool(VID, "--pages", "1", key="")
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 0, log)


if __name__ == "__main__":
    unittest.main()
