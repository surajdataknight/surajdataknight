import unittest

from ask.issue import cited_only, question_of


class Issue(unittest.TestCase):
    def test_cited_sources_are_renumbered_in_order(self):
        kept = [{"n": 1, "score": .5}, {"n": 2, "score": .9}, {"n": 3, "score": .8}]
        sentences = [{"text": "a", "sources": [1, 3]}, {"text": "b", "sources": [3]}]
        s, src = cited_only(sentences, kept)
        self.assertEqual([x["n"] for x in src], [3, 1])  # highest confidence first
        self.assertEqual([x["sources"] for x in s], [[2, 1], [1]])

    def test_question_from_form_or_title(self):
        self.assertEqual(question_of({"title": "ask: ", "body": "### Your question\n\nwhat is  it?"}), "what is it?")
        self.assertEqual(question_of({"title": "ask: what is it?", "body": ""}), "what is it?")


if __name__ == "__main__":
    unittest.main()
