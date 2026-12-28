import unittest
from main import (
    RECIPES, ingredient_names, normalize_unit, to_base,
    recipe_status, available_recipes
)


class RecipeCliTests(unittest.TestCase):
    def test_ingredient_names_are_unique_and_keep_order(self):
        names = ingredient_names()
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(names[0], "קמח")

    def test_unit_aliases_and_unknown_unit(self):
        self.assertEqual(normalize_unit("כוסות"), "כוס")
        self.assertEqual(normalize_unit("ק״ג"), "קילו")
        with self.assertRaises(ValueError):
            normalize_unit("דלי")

    def test_general_and_ingredient_specific_conversions(self):
        self.assertEqual(to_base("מים", 2, "כוס"), ("volume", 500))
        self.assertEqual(to_base("קמח", 2, "כוס"), ("mass", 280))
        self.assertEqual(to_base("סוכר", 1, "קילו"), ("mass", 1000))

    def test_negative_quantity_is_rejected(self):
        with self.assertRaises(ValueError):
            to_base("קמח", -1, "כוס")

    def test_zero_quantity_does_not_satisfy_positive_need(self):
        recipe = {"name": "בדיקה", "ingredients": [("קמח", 1, "כוס")]}
        ready, count, missing = recipe_status(recipe, {"קמח": (0, "כוס")})
        self.assertFalse(ready)
        self.assertEqual(count, 1)
        self.assertEqual(missing, ["קמח"])

    def test_conversion_allows_equivalent_units(self):
        recipe = {"name": "בדיקה", "ingredients": [("סוכר", 100, "גרם")]}
        ready, count, missing = recipe_status(recipe, {"סוכר": (1, "כוס")})
        self.assertTrue(ready)
        self.assertEqual((count, missing), (0, []))

    def test_insufficient_stock(self):
        recipe = {"name": "בדיקה", "ingredients": [("קמח", 2, "כוס")]}
        ready, count, missing = recipe_status(recipe, {"קמח": (200, "גרם")})
        self.assertFalse(ready)
        self.assertEqual(missing, ["קמח"])

    def test_incompatible_dimensions_are_missing(self):
        recipe = {"name": "בדיקה", "ingredients": [("ביצים", 2, "יחידה")]}
        ready, _, missing = recipe_status(recipe, {"ביצים": (500, "גרם")})
        self.assertFalse(ready)
        self.assertEqual(missing, ["ביצים"])

    def test_missing_up_to_two(self):
        inventory = {"קמח": (2, "כוס"), "סוכר": (1, "כוס"),
                     "ביצים": (3, "יחידה"), "קקאו": (4, "כף"),
                     "חלב": (1, "כוס")}
        matches = available_recipes(inventory, max_missing=2)
        self.assertIn("עוגת שוקולד", [recipe["name"] for recipe, _ in matches])

    def test_empty_inventory_does_not_match_complete_recipes(self):
        self.assertEqual(available_recipes({}), [])
        self.assertEqual(available_recipes({}, max_missing=2), [])


if __name__ == "__main__":
    unittest.main()
