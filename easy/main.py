"""מטבח CLI: ניהול מלאי ובדיקת מתכונים. ללא ספריות חיצוניות."""
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

# מתכונים מוגדרים בקוד. כל רכיב: שם, כמות, יחידה.
RECIPES = [
    {"name": "עוגת שוקולד", "ingredients": [
        ("קמח", 2, "כוס"), ("סוכר", 1, "כוס"), ("ביצים", 3, "יחידה"),
        ("קקאו", 4, "כף"), ("חלב", 1, "כוס"),
    ]},
    {"name": "פנקייק", "ingredients": [
        ("קמח", 1.5, "כוס"), ("חלב", 1, "כוס"), ("ביצים", 2, "יחידה"),
        ("סוכר", 2, "כף"), ("אבקת אפייה", 2, "כפית"),
    ]},
    {"name": "פסטה ברוטב עגבניות", "ingredients": [
        ("פסטה", 250, "גרם"), ("עגבניות", 4, "יחידה"),
        ("שום", 2, "שן"), ("שמן זית", 2, "כף"), ("מלח", 1, "כפית"),
    ]},
    {"name": "סלט ישראלי", "ingredients": [
        ("עגבניות", 3, "יחידה"), ("מלפפון", 2, "יחידה"),
        ("בצל", 0.5, "יחידה"), ("פטרוזיליה", 2, "כף"),
        ("שמן זית", 1, "כף"), ("מלח", 0.5, "כפית"),
    ]},
    {"name": "עוגיות חמאה", "ingredients": [
        ("קמח", 2, "כוס"), ("חמאה", 200, "גרם"),
        ("סוכר", 0.5, "כוס"), ("ביצים", 1, "יחידה"),
    ]},
]

# יחידות בסיס: גרם, מ״ל, יחידה, שן. כוס כללית = 250 מ״ל.
UNIT_ALIASES = {
    "גרם": "גרם", "גרמים": "גרם", "ג": "גרם",
    "קילו": "קילו", "קילוגרם": "קילו", "קג": "קילו", "ק״ג": "קילו",
    "מל": "מ״ל", "מ״ל": "מ״ל", "מיליליטר": "מ״ל",
    "ליטר": "ליטר", "ל": "ליטר",
    "כוס": "כוס", "כוסות": "כוס",
    "כף": "כף", "כפות": "כף",
    "כפית": "כפית", "כפיות": "כפית",
    "יחידה": "יחידה", "יחידות": "יחידה", "יח": "יחידה",
    "שן": "שן", "שיניים": "שן",
}
# המרות ספציפיות למצרך (כוס -> גרם); שאר הכוסות הן 250 מ״ל.
CUP_GRAMS = {"קמח": 140, "סוכר": 200, "קקאו": 100, "אורז": 190}
VOLUME_ML = {"כוס": 250, "כף": 15, "כפית": 5, "ליטר": 1000, "מ״ל": 1}
MASS_GRAMS = {"קילו": 1000, "גרם": 1}


def normalize_unit(unit: str) -> str:
    key = unit.strip().lower().replace(" ", "")
    if key not in UNIT_ALIASES:
        raise ValueError(f"יחידה לא מוכרת: {unit}")
    return UNIT_ALIASES[key]


def to_base(name: str, amount: float, unit: str) -> Tuple[str, float]:
    """ממיר לכמות בסיסית; מחזיר (סוג יחידה בסיסית, כמות)."""
    if amount < 0:
        raise ValueError("הכמות לא יכולה להיות שלילית")
    u = normalize_unit(unit)
    if u in MASS_GRAMS:
        return "mass", amount * MASS_GRAMS[u]
    if u in VOLUME_ML:
        if u == "כוס" and name in CUP_GRAMS:
            return "mass", amount * CUP_GRAMS[name]
        return "volume", amount * VOLUME_ML[u]
    if u == "יחידה":
        return "count", amount
    if u == "שן":
        return "clove", amount
    raise ValueError(f"לא ניתן להמיר את היחידה {unit}")


def inventory_to_base(inventory: Dict[str, Tuple[float, str]]) -> Dict[str, Tuple[str, float]]:
    result = {}
    for name, (amount, unit) in inventory.items():
        result[name] = to_base(name, amount, unit)
    return result


def ingredient_names(recipes=RECIPES) -> List[str]:
    """אוסף שמות ייחודיים, תוך שמירה על סדר הופעתם."""
    return list(dict.fromkeys(name for recipe in recipes
                              for name, _, _ in recipe["ingredients"]))


def recipe_status(recipe: dict, inventory: Dict[str, Tuple[float, str]]) -> Tuple[bool, int, List[str]]:
    """מחזיר האם אפשר להכין, מספר חסרים ורשימת חסרים."""
    stock = inventory_to_base(inventory)
    missing = []
    for name, needed, unit in recipe["ingredients"]:
        kind, required = to_base(name, needed, unit)
        available = stock.get(name)
        if available is None or available[0] != kind or available[1] + 1e-9 < required:
            missing.append(name)
    return not missing, len(missing), missing


def available_recipes(inventory: Dict[str, Tuple[float, str]], max_missing: Optional[int] = None):
    matches = []
    for recipe in RECIPES:
        ready, missing_count, missing = recipe_status(recipe, inventory)
        if ready or (max_missing is not None and missing_count <= max_missing):
            matches.append((recipe, missing))
    return matches


def read_amount(prompt: str) -> float:
    raw = input(prompt).strip().replace(",", ".")
    value = float(raw)
    if value < 0:
        raise ValueError("הכמות לא יכולה להיות שלילית")
    return value


def show_recipes():
    for recipe in RECIPES:
        print(f"\n{recipe['name']}")
        for name, amount, unit in recipe["ingredients"]:
            print(f"  • {name}: {amount:g} {unit}")


def manage_inventory(inventory: Dict[str, Tuple[float, str]]):
    names = ingredient_names()
    print("\\nכל המצרכים שמופיעים במתכונים (ללא כפילויות):")
    print(", ".join(names))
    action = input("\\nהקלד: הזנה / הוספה / עריכה / מחיקה / חזרה: ").strip()
    if action == "חזרה":
        return
    if action == "הזנה":
        # מעבר על כל המצרכים הייחודיים; אפשר לדלג על מצרכים שאין בבית.
        for name in names:
            answer = input(f"יש לך {name}? (כן/לא): ").strip().lower()
            if answer not in ("כן", "כ", "yes", "y"):
                continue
            try:
                amount = read_amount(f"כמות של {name}: ")
                unit = normalize_unit(input("יחידה: "))
                to_base(name, amount, unit)
                inventory[name] = (amount, unit)
            except (ValueError, OverflowError) as exc:
                print(f"לא נשמר: {exc}")
        return
    name = input("שם המצרך: ").strip()
    if name not in names:
        print("המצרך לא מופיע באף מתכון.")
        return
    if action == "מחיקה":
        if name in inventory:
            del inventory[name]
            print("המצרך נמחק.")
        else:
            print("המצרך לא נמצא במלאי.")
        return
    if action not in ("הוספה", "עריכה"):
        print("פעולה לא מוכרת.")
        return
    if action == "עריכה" and name not in inventory:
        print("המצרך לא נמצא במלאי; השתמש בהוספה.")
        return
    try:
        amount = read_amount("כמה יש לך? ")
        unit = normalize_unit(input("באיזו יחידה? (גרם/קילו/מ״ל/ליטר/כוס/כף/כפית/יחידה/שן): "))
        if action == "הוספה" and name in inventory:
            old_kind, old_amount = to_base(name, *inventory[name])
            new_kind, new_amount = to_base(name, amount, unit)
            if old_kind != new_kind:
                print("אי אפשר לצרף כמויות מסוגי יחידות שונים. בחר עריכה כדי להחליף.")
                return
            base_unit = {"mass": "גרם", "volume": "מ״ל", "count": "יחידה", "clove": "שן"}[old_kind]
            inventory[name] = (old_amount + new_amount, base_unit)
        else:
            inventory[name] = (amount, unit)
        print("המלאי עודכן.")
    except (ValueError, OverflowError) as exc:
        print(f"שגיאה: {exc}")

def enter_inventory(inventory: Dict[str, Tuple[float, str]]):
    print("\nהזן כמויות. מצרך שאינו מופיע במתכונים יידחה.")
    for name in ingredient_names():
        answer = input(f"יש לך {name}? (כן/לא): ").strip()
        if answer not in ("כן", "כ", "yes", "y"):
            continue
        try:
            amount = read_amount(f"כמות של {name}: ")
            unit = normalize_unit(input("יחידה: "))
            to_base(name, amount, unit)  # בדיקת תקינות והיתכנות המרה
            inventory[name] = (amount, unit)
        except (ValueError, OverflowError) as exc:
            print(f"לא נשמר: {exc}")


def print_matches(max_missing=None):
    matches = available_recipes(inventory, max_missing)
    if not matches:
        print("לא נמצאו מתכונים מתאימים.")
        return
    for recipe, missing in matches:
        if missing:
            print(f"• {recipe['name']} — חסרים: {', '.join(missing)}")
        else:
            print(f"• {recipe['name']} — יש את כל המצרכים!")


def main():
    inventory: Dict[str, Tuple[float, str]] = {}
    while True:
        print("\n=== המטבח שלי ===")
        print("1 - הצגת כל המתכונים")
        print("2 - הוספה, עריכה או מחיקה של מוצרים במלאי")
        print("3 - מתכונים שיש לי את כל המצרכים עבורם")
        print("4 - מתכונים שחסרים בהם עד 2 מצרכים")
        print("0 - יציאה")
        choice = input("בחירה: ").strip()
        if choice == "1":
            show_recipes()
        elif choice == "2":
            manage_inventory(inventory)
        elif choice == "3":
            print_matches()
        elif choice == "4":
            print_matches(max_missing=2)
        elif choice == "0":
            print("להתראות!")
            break
        else:
            print("בחירה לא תקינה. נסה שוב.")


if __name__ == "__main__":
    main()
