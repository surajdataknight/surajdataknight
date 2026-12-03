import datetime as dt
import io
import json
import os
import unittest
import xml.dom.minidom
from unittest import mock

from digest import agents, commits, render
from digest.llm import LLMError

NOW = dt.datetime(2026, 12, 2, 2, 0, tzinfo=dt.timezone.utc)


def C(repo, sha, subject, day):
    return {"repo": repo, "sha": sha, "subject": subject, "date": f"2026-{day}T10:00:00Z", "repo_description": f"{repo} desc"}


COMMITS = [
    C("modelmesh", "aaa1111", "Catch early stream stalls and reject empty chunks", "12-01"),
    C("modelmesh", "bbb2222", "Re-arm the client write deadline after reading the request body", "11-30"),
    C("last-ferry", "ccc3333", "add a browser page to play in", "11-29"),
    C("last-ferry", "ddd4444", "beat the clock: match clock, clues, relic and ferry", "11-28"),
    C("second-shooter", "eee5555", "split cameras without a serial number by top folder", "11-27"),
]


class FakeLLM:
    """Answers by which system prompt it gets."""

    def __init__(self, writer, verdicts, fixes=None, verdicts2=None, planner=None, writer2=None):
        self.writer, self.verdicts, self.fixes, self.verdicts2 = writer, verdicts, fixes, verdicts2
        self.writer2, self.writer_calls, self.short = writer2, [], None
        self.planner = planner or {"tasks": [{"repo": "modelmesh", "query": "stream stalls deadline"},
                                             {"repo": "last-ferry", "query": "browser clock"}]}
        self.judge_calls = 0

    def __call__(self, messages, max_tokens=0, reasoning_effort=None):
        sys = messages[0]["content"]
        if sys == agents.PLANNER:
            return json.dumps(self.planner)
        if sys == agents.WRITER:
            self.writer_calls.append(messages[1]["content"])
            first = len(self.writer_calls) == 1 or self.writer2 is None
            return json.dumps({"claims": self.writer if first else self.writer2})
        if sys == agents.SHORTENER:
            return json.dumps({"lines": self.short or []})
        if sys == agents.REVISER:
            return json.dumps({"fixes": self.fixes or []})
        if sys == agents.JUDGE:
            self.judge_calls += 1
            v = self.verdicts if self.judge_calls == 1 else self.verdicts2
            if isinstance(v, Exception):
                raise v
            return json.dumps({"verdicts": v})
        raise AssertionError("unknown prompt")


def window(cs=COMMITS, label="week"):
    return {"label": label, "since": NOW - dt.timedelta(days=7), "until": NOW, "commits": cs}


class TestWindow(unittest.TestCase):
    def test_week_when_enough(self):
        w = commits.choose_window(NOW, lambda since: COMMITS)
        self.assertEqual(w["label"], "week")

    def test_widens_to_month(self):
        calls = []

        def fetch(since):
            calls.append((NOW - since).days)
            return COMMITS[:2] if len(calls) == 1 else COMMITS
        w = commits.choose_window(NOW, fetch)
        self.assertEqual((w["label"], calls), ("month", [7, 30]))


class TestBody(unittest.TestCase):
    def test_trailers_and_tool_credits_are_stripped(self):
        body = "\nFix the stall.\n\nSigned-off-by: A <a@b.c>\nCo-Authored-By: Someone <x@y.z>\nGenerated with Some Tool\n"
        self.assertEqual(commits._trim(body), "Fix the stall.")

    def test_long_body_is_cut_at_a_line(self):
        out = commits._trim("\n".join(["word " * 20] * 30))
        self.assertTrue(out.endswith("[...]") and len(out) <= commits.BODY_CHARS + 10)

    def test_number_in_body_counts_as_source(self):
        cs = [dict(COMMITS[0], body="The clock runs 15 minutes.")] + COMMITS[1:]
        llm = FakeLLM([{"text": "Made the match last 15 minutes.", "cites": ["c1"]}], [{"i": 0, "supported": True}])
        run = agents.run(window(cs), llm)
        self.assertEqual(run["rows"][0]["kind"], "add")


class TestLLM(unittest.TestCase):
    def test_bad_json_is_asked_again_without_the_json_check(self):
        import io
        import os
        import urllib.error
        from unittest import mock
        from digest import llm
        sent = []

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout=0):
            sent.append(json.loads(req.data))
            if len(sent) == 1:
                raise urllib.error.HTTPError(req.full_url, 400, "bad", {},
                                             io.BytesIO(b'{"error": {"code": "json_validate_failed"}}'))
            return Resp(json.dumps({"choices": [{"message": {"content": 'Here: {"ok": true}'}}]}).encode())

        with mock.patch.dict(os.environ, {"LLM_API_KEY": "x"}), mock.patch("urllib.request.urlopen", fake_urlopen):
            out = llm.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(llm.parse_json(out), {"ok": True})
        self.assertIn("response_format", sent[0])
        self.assertNotIn("response_format", sent[1])

    def test_reply_cut_off_by_the_budget_is_named(self):
        import io
        import os
        from unittest import mock
        from digest import llm

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout=0):
            return Resp(json.dumps({"choices": [{"finish_reason": "length", "message": {"content": ""}}]}).encode())

        with mock.patch.dict(os.environ, {"LLM_API_KEY": "x"}), mock.patch("urllib.request.urlopen", fake_urlopen):
            with self.assertRaises(LLMError) as e:
                llm.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(str(e.exception), llm.CUT_OFF)


class TestWait(unittest.TestCase):
    def test_server_times_are_used(self):
        from digest.llm import _wait
        self.assertAlmostEqual(_wait({"Retry-After": "7"}, 0), 8)
        self.assertAlmostEqual(_wait({"x-ratelimit-reset-tokens": "929ms"}, 0), 1.929)
        self.assertAlmostEqual(_wait({"x-ratelimit-reset-tokens": "1m2.5s"}, 0), 63.5)
        self.assertEqual(_wait({}, 1), 20)
        self.assertEqual(_wait({"Retry-After": "1034"}, 0), 1035)   # chat() gives up on waits this long


class TestReason(unittest.TestCase):
    def test_ids_removed_and_sentence_closed(self):
        self.assertEqual(agents._reason("c1 says the window stays"), "The commit says the window stays.")
        self.assertEqual(agents._reason("commit c12's text has no 40%"), "The commit text has no 40%.")
        self.assertEqual(agents._reason("No mention of re‑arming"), "No mention of re-arming.")
        self.assertEqual(agents._reason(""), "Not stated by the cited commits.")
        self.assertEqual(agents._reason("c185aa3 says nothing of speed"), "C185aa3 says nothing of speed.")


class TestRun(unittest.TestCase):
    def test_clean_run_has_no_struck_lines(self):
        llm = FakeLLM([{"text": "Caught early stream stalls.", "cites": ["c1"]},
                       {"text": "Added a browser page to play in.", "cites": ["c4"]}],
                      [{"i": 0, "supported": True}, {"i": 1, "supported": True}])
        run = agents.run(window(), llm)
        self.assertEqual([r["kind"] for r in run["rows"]], ["add", "add"])
        self.assertTrue(run["rows"][0]["cites"][0].startswith("modelmesh@"))

    def test_code_check_strikes_made_up_number_and_writer_fixes_it(self):
        llm = FakeLLM([{"text": "Cut stream stalls by 40%.", "cites": ["c1"]},
                       {"text": "Added a browser page to play in.", "cites": ["c4"]}],
                      [{"i": 1, "supported": True}],
                      fixes=[{"i": 0, "drop": False, "text": "Caught early stream stalls.", "cites": ["c1"]}],
                      verdicts2=[{"i": 0, "supported": True}])
        run = agents.run(window(), llm)
        kinds = [(r["kind"], r.get("fix", False)) for r in run["rows"]]
        self.assertEqual(kinds, [("del", False), ("add", True), ("add", False)])
        self.assertIn("40", run["rows"][0]["reason"])

    def test_long_line_is_shortened_not_struck(self):
        long = "Re-armed the client write deadline before sending replies and after reading the body."
        llm = FakeLLM([{"text": long, "cites": ["c2"]}], [{"i": 0, "supported": True}])
        llm.short = [{"i": 0, "text": "Re-armed the client write deadline around replies"}]
        run = agents.run(window(), llm)
        self.assertEqual([(r["kind"], r["text"]) for r in run["rows"]],
                         [("add", "Re-armed the client write deadline around replies.")])

    def test_shortener_sees_the_commits(self):
        seen = []

        def llm(messages, max_tokens=0, reasoning_effort=None):
            seen.append(messages[1]["content"])
            return '{"lines": [{"i": 0, "text": "Caught early stream stalls"}]}'
        pool = {"c1": dict(COMMITS[0], body="Stalls in the first second are caught.")}
        claims = [{"text": "Caught stream stalls in the first second and rejected empty chunks in replies.", "cites": ["c1"]}]
        agents.shorten(claims, pool, llm)
        self.assertEqual(claims[0]["text"], "Caught early stream stalls.")
        self.assertIn("Stalls in the first second are caught.", seen[0])

    def test_shortening_that_drops_empty_is_refused(self):
        def llm(messages, max_tokens=0, reasoning_effort=None):
            return ('{"lines": [{"i": 0, "text": "Reset the deadline to avoid replies"},'
                    ' {"i": 1, "text": "Avoided empty replies"},'
                    ' {"i": 2, "text": "Stopped the stream from retrying"}]}')
        pool = {"c1": COMMITS[1]}
        a = "Re-armed the client write deadline before replies so clients avoid an empty reply."
        b = "Re-armed the client write deadline before replies so clients don't get empty replies."
        c = "Stopped the stream from not retrying when the upstream connection drops early."
        claims = [{"text": t, "cites": ["c1"]} for t in (a, b, c)]
        agents.shorten(claims, pool, llm)
        self.assertEqual(claims[0]["text"], a)                       # "empty" gone, "reply" kept: refused
        self.assertEqual(claims[1]["text"], "Avoided empty replies.")  # same meaning: accepted
        self.assertEqual(claims[2]["text"], c)                       # "not" gone, "retrying" kept: refused

    def test_only_the_shortener_thinks_low(self):
        efforts = {}

        def llm(messages, max_tokens=0, **kw):
            efforts[messages[0]["content"]] = kw.get("reasoning_effort")
            return '{"lines": [], "claims": []}'
        agents.shorten([{"text": "x" * 80, "cites": []}], {}, llm)
        agents._ask(llm, agents.WRITER, "u")
        self.assertEqual(efforts, {agents.SHORTENER: "low", agents.WRITER: None})

    def test_chat_sends_effort_only_when_set(self):
        from digest import llm as L
        sent = []

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def urlopen(req, timeout=None):
            sent.append(json.loads(req.data))
            return Resp(b'{"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}')
        with mock.patch.dict(os.environ, {"LLM_API_KEY": "k"}), \
                mock.patch.object(L.urllib.request, "urlopen", urlopen):
            L.chat([], reasoning_effort="low")
            L.chat([])
        self.assertEqual(sent[0]["reasoning_effort"], "low")
        self.assertNotIn("reasoning_effort", sent[1])

    def test_flip_check(self):
        self.assertFalse(agents._flipped("Caught stalls and rejected empty chunks in replies.", "Caught early stalls."))
        self.assertTrue(agents._flipped("Avoided an empty reply.", "Avoided replies."))
        self.assertFalse(agents._flipped("Ran only the fast tests.", "Ran only fast tests."))

    def test_unreadable_reply_is_asked_once_more(self):
        calls = []

        def llm(messages, max_tokens=0):
            calls.append(1)
            return "sorry" if len(calls) == 1 else '{"claims": []}'
        self.assertEqual(agents._ask(llm, "s", "u"), {"claims": []})
        self.assertEqual(len(calls), 2)

    def test_cut_off_reply_is_asked_once_more(self):
        from digest.llm import CUT_OFF
        calls = []

        def llm(messages, max_tokens=0):
            calls.append(1)
            if len(calls) == 1:
                raise LLMError(CUT_OFF)
            return '{"claims": []}'
        self.assertEqual(agents._ask(llm, "s", "u"), {"claims": []})
        self.assertEqual(len(calls), 2)

    def test_missing_repo_gets_a_second_ask(self):
        llm = FakeLLM([{"text": "Caught early stream stalls.", "cites": ["c1"]}],
                      [{"i": 0, "supported": True}, {"i": 1, "supported": True}],
                      writer2=[{"text": "Added a browser page to play in.", "cites": ["c4"]},
                               {"text": "Caught stalls again.", "cites": ["c1"]}])  # wrong repo: ignored
        run = agents.run(window(), llm)
        self.assertEqual([r["text"] for r in run["rows"]],
                         ["Caught early stream stalls.", "Added a browser page to play in."])
        self.assertEqual(len(llm.writer_calls), 2)
        self.assertIn("Cover each of these repositories: last-ferry.", llm.writer_calls[1])
        self.assertNotIn("modelmesh", llm.writer_calls[1])

    def test_reviser_renumbered_from_zero_is_matched_by_order(self):
        llm = FakeLLM([{"text": "Added a browser page to play in.", "cites": ["c4"]},
                       {"text": "Made the router much faster.", "cites": ["c1"]}],
                      [{"i": 0, "supported": True}, {"i": 1, "supported": False, "reason": "No speed claim."}],
                      fixes=[{"i": 0, "drop": False, "text": "Caught early stream stalls.", "cites": ["c1"]}],
                      verdicts2=[{"i": 0, "supported": True}])
        run = agents.run(window(), llm)
        self.assertEqual([(r["kind"], r["text"]) for r in run["rows"]],
                         [("add", "Added a browser page to play in."), ("del", "Made the router much faster."),
                          ("add", "Caught early stream stalls.")])

    def test_judge_strike_with_drop(self):
        llm = FakeLLM([{"text": "Made the router much faster.", "cites": ["c1"]},
                       {"text": "Added a browser page to play in.", "cites": ["c4"]}],
                      [{"i": 0, "supported": False, "reason": "No commit says it got faster."}, {"i": 1, "supported": True}],
                      fixes=[{"i": 0, "drop": True}])
        run = agents.run(window(), llm)
        self.assertEqual([r["kind"] for r in run["rows"]], ["del", "add"])
        self.assertEqual(run["rows"][0]["reason"], "No commit says it got faster.")

    def test_fix_that_fails_again_is_dropped(self):
        llm = FakeLLM([{"text": "Made the router much faster.", "cites": ["c1"]},
                       {"text": "Added a browser page to play in.", "cites": ["c4"]}],
                      [{"i": 0, "supported": False, "reason": "No speed claim in commits."}, {"i": 1, "supported": True}],
                      fixes=[{"i": 0, "text": "Made streams faster.", "cites": ["c1"]}],
                      verdicts2=[{"i": 0, "supported": False, "reason": "still not stated"}])
        run = agents.run(window(), llm)
        self.assertEqual([r["kind"] for r in run["rows"]], ["del", "add"])

    def test_everything_struck_publishes_nothing(self):
        llm = FakeLLM([{"text": "Did something.", "cites": ["c99"]}], [], fixes=[])
        self.assertIsNone(agents.run(window(), llm))

    def test_wrong_repo_name_is_struck(self):
        llm = FakeLLM([{"text": "Added a browser page to modelmesh.", "cites": ["c4"]},
                       {"text": "Caught early stream stalls.", "cites": ["c1"]}],
                      [{"i": 1, "supported": True}], fixes=[])
        run = agents.run(window(), llm)
        self.assertIn("modelmesh", run["rows"][0]["reason"])

    def test_unknown_cite_is_struck(self):
        llm = FakeLLM([{"text": "Did something.", "cites": ["c99"]},
                       {"text": "Caught early stream stalls.", "cites": ["c1"]}],
                      [{"i": 1, "supported": True}], fixes=[])
        run = agents.run(window(), llm)
        self.assertEqual(run["rows"][0]["kind"], "del")

    def test_judge_unreachable_publishes_nothing(self):
        llm = FakeLLM([{"text": "Caught early stream stalls.", "cites": ["c1"]}], LLMError("HTTP 503"))
        self.assertIsNone(agents.run(window(), llm))

    def test_missing_verdict_publishes_nothing(self):
        llm = FakeLLM([{"text": "Caught early stream stalls.", "cites": ["c1"]},
                       {"text": "Added a browser page to play in.", "cites": ["c4"]}],
                      [{"i": 0, "supported": True}])
        self.assertIsNone(agents.run(window(), llm))

    def test_bad_planner_falls_back(self):
        llm = FakeLLM([{"text": "Caught early stream stalls.", "cites": ["c1"]}], [{"i": 0, "supported": True}],
                      planner={"tasks": [{"repo": "not-a-repo", "query": "x"}]})
        run = agents.run(window(), llm)
        self.assertTrue(run["plan"]["fallback"])
        self.assertEqual(run["plan"]["tasks"][0]["repo"], "modelmesh")

    def test_no_commits(self):
        self.assertIsNone(agents.run(window([]), FakeLLM([], [])))


class TestRender(unittest.TestCase):
    def test_svg_parses_and_escapes(self):
        llm = FakeLLM([{"text": "Fixed <script> & \"quotes\" in a long line that will not fit beside two cites ok", "cites": ["c1", "c2"]},
                       {"text": "Cut stalls by 40%.", "cites": ["c1"]}],
                      [{"i": 0, "supported": True}], fixes=[{"i": 1, "drop": True}])
        run = agents.run(window(), llm)
        out = render.svg(run)
        xml.dom.minidom.parseString(out)
        self.assertIn("&lt;script&gt;", out)
        self.assertIn("…", out)
        self.assertIn("+1", out)

    def test_month_label(self):
        llm = FakeLLM([{"text": "Caught early stream stalls.", "cites": ["c1"]}], [{"i": 0, "supported": True}])
        out = render.svg(agents.run(window(label="month"), llm))
        self.assertIn("this-month.md", out)
        self.assertIn("judge passed every line", out)


if __name__ == "__main__":
    unittest.main()
