import unittest

from ask.issue import cited_only, question_of


class Issue(unittest.TestCase):
    def test_cited_sources_are_renumbered_in_order(self):
        kept = [{"n": 1}, {"n": 2}, {"n": 3}]
        sentences = [{"text": "a", "sources": [1, 3]}, {"text": "b", "sources": [3]}]
        s, src = cited_only(sentences, kept)
        self.assertEqual([x["sources"] for x in s], [[1, 2], [2]])
        self.assertEqual(src, [{"n": 1}, {"n": 3}])

    def test_question_from_form_or_title(self):
        self.assertEqual(question_of({"title": "ask: ", "body": "### Your question\n\nwhat is  it?"}), "what is it?")
        self.assertEqual(question_of({"title": "ask: what is it?", "body": ""}), "what is it?")


if __name__ == "__main__":
    unittest.main()
