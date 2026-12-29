import unittest
from itertools import product

from generate import FilterError, expand, fill_lists

TAGS = {"remote trade", "rare"}


def matches(search, true_terms):
    """Evaluate a bracket-free search string the way the game does."""
    return all(
        any(
            (term.removeprefix("!") in true_terms) != term.startswith("!")
            for term in clause.split(",")
        )
        for clause in search.split("&")
    )


class ExpandTest(unittest.TestCase):
    def test_plain_string_is_unchanged(self):
        self.assertEqual(expand("0*,1*&!#rare&count2-", TAGS), "0*,1*&!#rare&count2-")

    def test_brackets_keep_their_meaning(self):
        terms = ["shiny", "shadow", "costume", "xxl", "lucky"]
        expanded = expand("(shiny&!shadow),(costume&(xxl,(lucky&shiny)))", TAGS)
        self.assertNotIn("(", expanded)
        for values in product([False, True], repeat=len(terms)):
            shiny, shadow, costume, xxl, lucky = values
            on = {term for term, value in zip(terms, values) if value}
            expected = (shiny and not shadow) or (costume and (xxl or (lucky and shiny)))
            self.assertEqual(matches(expanded, on), expected, on)

    def test_mistakes_are_refused(self):
        for search in ("0attack*0defense&0hp", "!#raer", "shiney", "(shiny", "shiny)", "shiny&", "shiny,,xxl"):
            with self.subTest(search), self.assertRaises(FilterError):
                expand(search, TAGS)

    def test_several_negations_in_one_or_are_refused(self):
        for search in ("!shiny,!xxl", "(!shiny&lucky),(!xxl&costume)"):
            with self.subTest(search), self.assertRaises(FilterError):
                expand(search, TAGS)

    def test_negated_iv_is_refused(self):
        with self.assertRaises(FilterError):
            expand("shiny&!0attack", TAGS)

    def test_lists(self):
        lists = {"event": {"201": "Unown", "327": "Spinda"}}
        self.assertEqual(fill_lists("shiny,{event}", lists), "shiny,201,327")
        self.assertEqual(fill_lists("shiny&!{event}", lists), "shiny&!201&!327")

    def test_unknown_list_is_refused(self):
        with self.assertRaises(FilterError):
            fill_lists("{nope}", {"rare": {"151": "Mew"}})


if __name__ == "__main__":
    unittest.main()
