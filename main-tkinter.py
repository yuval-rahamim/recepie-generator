import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from collections import deque
from math import isfinite

# ============================================================
# What's in My Kitchen?
# פורמט הקבצים: JSON Lines (כל שורה היא אובייקט JSON נפרד)
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
RECIPES_FILE = BASE_DIR / "recipes.txt"
INGREDIENTS_FILE = BASE_DIR / "ingredients.txt"
CONVERSIONS_FILE = BASE_DIR / "conversions.txt"

BG = "#FFF8EF"
BROWN = "#9C5B32"
GREEN = "#A8C69F"
ORANGE = "#E6B77A"

recipes = []
user_ingredients = []
conversions = []
displayed_recipes = []


# -----------------------------
# עזר: קריאה וכתיבה של JSON Lines
# -----------------------------

def read_json_lines(path):
    """מחזירה רשימת אובייקטים מקובץ שבו כל שורה היא JSON נפרד."""
    if not path.exists():
        return []
    result = []
    with path.open("r", encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"שגיאת JSON בקובץ {path.name}, שורה {line_number}: {error}"
                ) from error
            if not isinstance(item, dict):
                raise ValueError(
                    f"בקובץ {path.name}, שורה {line_number}, נדרש אובייקט JSON."
                )
            result.append(item)
    return result


def write_json_lines(path, items):
    """שומרת כל אובייקט בשורה נפרדת, עם תמיכה מלאה בעברית."""
    with path.open("w", encoding="utf-8") as file:
        for item in items:
            file.write(json.dumps(item, ensure_ascii=False) + "\n")


def normalize_name(value):
    return str(value).strip().casefold()


def validate_positive_number(value, field_name):
    try:
        number = float(str(value).replace(",", ".").strip())
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} חייב להיות מספר.")
    if not isfinite(number) or number <= 0:
        raise ValueError(f"{field_name} חייב להיות מספר חיובי.")
    return number


def format_number(value):
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def validate_ingredient(item, context="מצרך"):
    if not isinstance(item, dict):
        raise ValueError(f"{context}: נדרש מילון.")
    name = str(item.get("name", "")).strip()
    if not name:
        raise ValueError(f"{context}: יש למלא שם מצרך.")

    # מלאי ללא הגבלה אינו דורש כמות או יחידת מידה.
    if bool(item.get("unlimited", False)):
        return {"name": name, "unlimited": True}

    unit = str(item.get("unit", "")).strip()
    amount = validate_positive_number(item.get("amount"), f"כמות של {name or context}")
    if not unit:
        raise ValueError(f"{context}: יש למלא יחידת מידה.")
    return {"name": name, "amount": amount, "unit": unit, "unlimited": False}


def validate_recipe(recipe, line_number=None):
    prefix = f"מתכון בשורה {line_number}" if line_number else "מתכון"
    if not str(recipe.get("name", "")).strip():
        raise ValueError(f"{prefix}: חסר שם מתכון.")
    ingredients = recipe.get("ingredients")
    if not isinstance(ingredients, list) or not ingredients:
        raise ValueError(f"{prefix}: רשימת המצרכים חייבת להיות רשימה לא ריקה.")
    clean_ingredients = [
        validate_ingredient(item, f"מרכיב במתכון {recipe['name']}")
        for item in ingredients
    ]
    category = str(recipe.get("category", "")).strip()
    if not category:
        raise ValueError(f"{prefix}: חסרה קטגוריה.")
    return {
        "name": str(recipe["name"]).strip(),
        "category": category,
        "ingredients": clean_ingredients,
        "vegan": bool(recipe.get("vegan", False)),
        "gluten_free": bool(recipe.get("gluten_free", False)),
        "kosher": str(recipe.get("kosher", "פרווה")).strip(),
        "instructions": str(recipe.get("instructions", "")).strip(),
    }


def validate_conversion(item):
    name = str(item.get("name", "")).strip()
    from_unit = str(item.get("from_unit", "")).strip()
    unit = str(item.get("unit", "")).strip()
    amount = validate_positive_number(item.get("amount"), "כמות ההמרה")
    if not name or not from_unit or not unit:
        raise ValueError("בכל המרה יש למלא שם מצרך, יחידת מקור ויחידת יעד.")
    if normalize_name(from_unit) == normalize_name(unit):
        raise ValueError("יחידת המקור ויחידת היעד חייבות להיות שונות.")
    return {
        "name": name,
        "from_unit": from_unit,
        "amount": amount,
        "unit": unit,
    }


# -----------------------------
# טעינת ושמירת נתונים
# -----------------------------

def load_recipes():
    global recipes
    try:
        raw = read_json_lines(RECIPES_FILE)
        recipes = [validate_recipe(item, i) for i, item in enumerate(raw, 1)]
        print(f"[recipes] נטענו {len(recipes)} מתכונים.")
    except (OSError, ValueError) as error:
        recipes = []
        messagebox.showerror("שגיאה בטעינת מתכונים", str(error))


def load_ingredients_file(path):
    raw = read_json_lines(Path(path))
    return [validate_ingredient(item, "מצרך בקובץ") for item in raw]


def load_conversions():
    global conversions
    try:
        raw = read_json_lines(CONVERSIONS_FILE)
        conversions = [validate_conversion(item) for item in raw]
    except (OSError, ValueError) as error:
        conversions = []
        messagebox.showerror("שגיאה בטעינת המרות", str(error))


def save_ingredients():
    write_json_lines(INGREDIENTS_FILE, user_ingredients)


def save_conversions():
    write_json_lines(CONVERSIONS_FILE, conversions)


# -----------------------------
# מנגנון המרות
# -----------------------------

def conversion_graph(ingredient_name):
    """
    בונה גרף המרות עבור מצרך מסוים.
    המרה ספציפית למצרך מחליפה המרה כללית לאותו זוג יחידות.
    כל קשת נשמרת גם בכיוון ההפוך.
    """
    selected_edges = {}

    for conversion in conversions:
        conversion_name = normalize_name(conversion["name"])
        target_name = normalize_name(ingredient_name)

        if conversion_name not in ("הכל", target_name):
            continue

        source = normalize_name(conversion["from_unit"])
        target = normalize_name(conversion["unit"])
        is_specific = conversion_name == target_name

        key = (source, target)
        current = selected_edges.get(key)

        if current is None or (is_specific and not current[1]):
            selected_edges[key] = (conversion["amount"], is_specific)

    graph = {}
    for (source, target), (factor, _specific) in selected_edges.items():
        graph.setdefault(source, []).append((target, factor))
        graph.setdefault(target, []).append((source, 1.0 / factor))

    return graph


def convert_amount(amount, from_unit, to_unit, ingredient_name):
    """
    ממירה כמות באמצעות BFS בגרף היחידות.
    מחזירה None אם אין מסלול המרה.
    """
    if normalize_name(from_unit) == normalize_name(to_unit):
        return float(amount)

    graph = conversion_graph(ingredient_name)
    start = normalize_name(from_unit)
    destination = normalize_name(to_unit)

    queue = deque([(start, float(amount))])
    visited = {start}

    while queue:
        current_unit, current_amount = queue.popleft()

        for next_unit, factor in graph.get(current_unit, []):
            if next_unit in visited:
                continue
            converted = current_amount * factor
            if next_unit == destination:
                return converted
            visited.add(next_unit)
            queue.append((next_unit, converted))

    return None


# -----------------------------
# בדיקת כמויות ומצרכים חסרים
# -----------------------------

def get_missing_ingredients(recipe):
    """
    לכל מרכיב במתכון מחשבת כמה נשאר להשלים.
    כמויות ממספר רשומות מלאי של אותו מצרך נסכמות לאחר המרה
    ליחידת המתכון.
    """
    missing = []

    for required in recipe["ingredients"]:
        required_name = normalize_name(required["name"])
        required_unit = required["unit"]
        required_amount = float(required["amount"])
        available_amount = 0.0

        for owned in user_ingredients:
            if normalize_name(owned["name"]) != required_name:
                continue

            # אם אחד מרישומי המלאי מסומן ללא הגבלה, המצרך זמין בכל כמות.
            if owned.get("unlimited", False):
                available_amount = float("inf")
                break

            converted = convert_amount(
                owned["amount"], owned["unit"], required_unit, required["name"]
            )
            if converted is not None:
                available_amount += converted

        shortage = max(0.0, required_amount - available_amount)
        if shortage > 1e-8:
            missing.append({
                "name": required["name"],
                "amount": shortage,
                "unit": required_unit,
            })

    return missing


# -----------------------------
# העדפות וחיפוש
# -----------------------------

def check_preferences(recipe):
    if vegan_var.get() and not recipe["vegan"]:
        return False
    if gluten_var.get() and not recipe["gluten_free"]:
        return False

    selected_kosher = kosher_var.get()
    if selected_kosher != "הכל" and recipe["kosher"] != selected_kosher:
        return False

    return True


def get_matching_recipes(debug=False):
    matching = []
    for recipe in recipes:
        if not check_preferences(recipe):
            continue

        missing = get_missing_ingredients(recipe)
        if mode_var.get() == "exact":
            if not missing:
                matching.append(recipe)
        elif len(missing) <= 2:
            matching.append(recipe)

        if debug:
            print(f"[search] {recipe['name']}: חסרים {missing}")
    return matching


def refresh_categories():
    matching = get_matching_recipes()
    available_categories = list(dict.fromkeys(
        recipe["category"] for recipe in matching
    ))
    category_box["values"] = available_categories

    if category_var.get() not in available_categories:
        category_var.set(available_categories[0] if available_categories else "")

    category_status.config(
        text="נמצאו קטגוריות מתאימות!" if available_categories
        else "אין כרגע קטגוריות מתאימות לבחירה"
    )


def search_recipes():
    global displayed_recipes

    if not user_ingredients:
        messagebox.showwarning(
            "שימו לב", "הוסיפו מצרכים או העלו קובץ מצרכים לפני החיפוש."
        )
        return

    category = category_var.get()
    if not category:
        messagebox.showinfo("אין תוצאות", "אין קטגוריות מתאימות לבחירה.")
        return

    matching = get_matching_recipes(debug=True)
    displayed_recipes = [
        recipe for recipe in matching if recipe["category"] == category
    ]

    results_list.delete(0, tk.END)
    details_text.delete("1.0", tk.END)

    if not displayed_recipes:
        results_list.insert(tk.END, "לא נמצאו מתכונים מתאימים.")
        return

    for recipe in displayed_recipes:
        missing = get_missing_ingredients(recipe)
        if not missing:
            label = recipe["name"] + " ✓"
        else:
            label = f"{recipe['name']} - חסרים {len(missing)} מרכיבים"
        results_list.insert(tk.END, label)


def get_ingredient_conversion_details(required):
    """
    מחזירה פירוט של כל רשומות המלאי עבור מצרך במתכון,
    כולל המרה ליחידת המידה של המתכון.
    """
    name = normalize_name(required["name"])
    recipe_unit = required["unit"]

    details = []
    total_available = 0.0
    has_unlimited = False

    for owned in user_ingredients:
        if normalize_name(owned["name"]) != name:
            continue

        if owned.get("unlimited", False):
            has_unlimited = True
            details.append(
                f"• {owned['name']}: מלאי ללא הגבלה"
            )
            continue

        original_amount = float(owned["amount"])
        original_unit = owned["unit"]

        converted = convert_amount(
            original_amount,
            original_unit,
            recipe_unit,
            required["name"]
        )

        if converted is None:
            details.append(
                f"• {format_number(original_amount)} {original_unit}"
                f" → אין המרה זמינה ל-{recipe_unit}"
            )
            continue

        total_available += converted

        if normalize_name(original_unit) == normalize_name(recipe_unit):
            details.append(
                f"• {format_number(original_amount)} {original_unit}"
                f" (אין צורך בהמרה)"
            )
        else:
            details.append(
                f"• {format_number(original_amount)} {original_unit}"
                f" → {format_number(converted)} {recipe_unit}"
            )

    return details, total_available, has_unlimited

def show_recipe(_event=None):
    selection = results_list.curselection()
    if not selection or selection[0] >= len(displayed_recipes):
        return

    recipe = displayed_recipes[selection[0]]
    missing = get_missing_ingredients(recipe)

    # יצירת חלונית מתכון
    window = tk.Toplevel(root)
    window.title(f"מתכון - {recipe['name']}")
    window.geometry("650x700")
    window.configure(bg=BG)
    window.transient(root)
    window.grab_set()

    # כותרת
    tk.Label(
        window,
        text=f"🍽️ {recipe['name']}",
        font=("Arial", 20, "bold"),
        bg=BG,
        fg=BROWN,
        anchor="e",
        justify="right"
    ).pack(fill="x", padx=20, pady=15)

    # אזור פרטי המתכון
    info_frame = tk.Frame(window, bg=BG)
    info_frame.pack(fill="x", padx=20, pady=5)

    info_text = (
        f"קטגוריה: {recipe['category']}\n"
        f"סוג כשרות: {recipe['kosher']}\n"
        f"טבעוני: {'כן' if recipe['vegan'] else 'לא'}\n"
        f"ללא גלוטן: {'כן' if recipe['gluten_free'] else 'לא'}"
    )

    tk.Label(
        info_frame,
        text=info_text,
        font=("Arial", 11),
        bg=BG,
        justify="right",
        anchor="e"
    ).pack(fill="x")

    # אזור תוכן עם גלילה
    content_frame = tk.Frame(window, bg=BG)
    content_frame.pack(fill="both", expand=True, padx=20, pady=10)

    scrollbar = tk.Scrollbar(content_frame)
    scrollbar.pack(side="left", fill="y")

    recipe_text = tk.Text(
        content_frame,
        font=("Arial", 12),
        wrap="word",
        bg="white",
        fg="#333333",
        padx=15,
        pady=15,
        spacing1=4,
        spacing3=4,
        yscrollcommand=scrollbar.set,
        state="normal"
    )
    recipe_text.pack(side="right", fill="both", expand=True)

    scrollbar.config(command=recipe_text.yview)

    # הגדרת יישור לימין עבור כל הטקסט בעברית
    recipe_text.tag_configure(
        "rtl",
        justify="right",
        lmargin1=10,
        lmargin2=10,
        rmargin=10
    )

    recipe_text.tag_configure(
        "heading",
        justify="right",
        font=("Arial", 14, "bold"),
        foreground=BROWN,
        spacing1=12,
        spacing3=6
    )

    recipe_text.tag_configure(
        "normal",
        justify="right",
        font=("Arial", 12)
    )

    recipe_text.tag_configure(
        "success",
        justify="right",
        foreground="#278044",
        font=("Arial", 12, "bold")
    )

    recipe_text.tag_configure(
        "warning",
        justify="right",
        foreground="#C0392B",
        font=("Arial", 12, "bold")
    )

    def add_line(text, tag="normal"):
        recipe_text.insert(tk.END, text + "\n", tag)

    # מצרכים
    add_line("מצרכים", "heading")

    for item in recipe["ingredients"]:
        amount = format_number(item["amount"])
        add_line(
            f"• {item['name']} – {amount} {item['unit']}",
            "rtl"
        )

    # מצרכים חסרים
    add_line("", "normal")

    if missing:
        add_line("מצרכים שחסרים לך", "heading")

        for item in missing:
            amount = format_number(item["amount"])
            add_line(
                f"• {item['name']} – חסרים {amount} {item['unit']}",
                "warning"
            )
    else:
        add_line("✓ יש לך את כל המצרכים!", "success")

    # הוראות הכנה
    add_line("", "normal")
    add_line("הוראות הכנה", "heading")

    instructions = recipe.get("instructions", "")
    add_line(instructions, "rtl")

    # נעילת העריכה של הטקסט
    recipe_text.config(state="disabled")

    # כפתור סגירה
    tk.Button(
        window,
        text="סגירה",
        command=window.destroy,
        font=("Arial", 12, "bold"),
        bg=GREEN,
        padx=30,
        pady=8
    ).pack(pady=12)

    # אפשרות לסגור עם Escape
    window.bind("<Escape>", lambda _event: window.destroy())
    selection = results_list.curselection()

    if not selection or selection[0] >= len(displayed_recipes):
        return

    recipe = displayed_recipes[selection[0]]
    missing = get_missing_ingredients(recipe)

    details_text.delete("1.0", tk.END)

    details_text.insert(
        tk.END,
        f"🍽️ {recipe['name']}\n\n"
    )

    details_text.insert(
        tk.END,
        f"קטגוריה: {recipe['category']}\n"
    )

    details_text.insert(
        tk.END,
        f"סוג כשרות: {recipe['kosher']}\n"
    )

    details_text.insert(
        tk.END,
        f"טבעוני: {'כן' if recipe['vegan'] else 'לא'}\n"
    )

    details_text.insert(
        tk.END,
        f"ללא גלוטן: {'כן' if recipe['gluten_free'] else 'לא'}\n\n"
    )

    details_text.insert(
        tk.END,
        "🧾 מצרכים והמרות:\n"
    )

    for item in recipe["ingredients"]:

        required_amount = float(item["amount"])
        required_unit = item["unit"]

        details, total_available, unlimited = (
            get_ingredient_conversion_details(item)
        )

        details_text.insert(
            tk.END,
            f"\n{item['name']}\n",
            "ingredient"
        )

        details_text.insert(
            tk.END,
            f"  נדרש במתכון: "
            f"{format_number(required_amount)} {required_unit}\n"
        )

        if unlimited:
            details_text.insert(
                tk.END,
                "  ✓ יש לך מלאי ללא הגבלה\n"
            )

        elif details:
            details_text.insert(
                tk.END,
                "  המרות מהמלאי:\n"
            )

            for conversion_line in details:
                details_text.insert(
                    tk.END,
                    f"    {conversion_line}\n"
                )

            details_text.insert(
                tk.END,
                f"  סך הכל זמין: "
                f"{format_number(total_available)} {required_unit}\n"
            )

            if total_available >= required_amount:
                details_text.insert(
                    tk.END,
                    "  ✓ יש מספיק מהמלאי\n"
                )
            else:
                shortage = required_amount - total_available

                details_text.insert(
                    tk.END,
                    f"  ⚠ חסרים: "
                    f"{format_number(shortage)} {required_unit}\n"
                )

        else:
            details_text.insert(
                tk.END,
                "  ⚠ המצרך לא נמצא במלאי\n"
            )

    if missing:
        details_text.insert(
            tk.END,
            "\n⚠️ מצרכים שחסרים לך:\n"
        )

        for item in missing:
            details_text.insert(
                tk.END,
                f"• {item['name']} – חסרים "
                f"{format_number(item['amount'])} {item['unit']}\n"
            )

    else:
        details_text.insert(
            tk.END,
            "\n✓ יש לך את כל המצרכים!\n"
        )

    details_text.insert(
        tk.END,
        "\n👨‍🍳 הוראות הכנה:\n"
        + recipe["instructions"]
    )


# -----------------------------
# תצוגת מלאי ועדכון
# -----------------------------

def update_ingredients_label():
    if not user_ingredients:
        ingredients_label.config(text="עדיין לא הוזנו מצרכים")
        return

    lines = [
        (f"{item['name']} – ללא הגבלה" if item.get("unlimited", False)
         else f"{item['name']} – {format_number(item['amount'])} {item['unit']}")
        for item in user_ingredients
    ]
    ingredients_label.config(text="המצרכים שברשותכם: " + " | ".join(lines))


def on_inventory_changed():
    update_ingredients_label()
    refresh_categories()
    results_list.delete(0, tk.END)
    details_text.delete("1.0", tk.END)


def upload_ingredients():
    global user_ingredients
    filename = filedialog.askopenfilename(
        title="בחרו קובץ מצרכים",
        filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
    )
    if not filename:
        return

    try:
        loaded = load_ingredients_file(filename)
        user_ingredients = loaded
        save_ingredients()
        on_inventory_changed()
        messagebox.showinfo("הצלחה", f"נטענו {len(user_ingredients)} מצרכים.")
    except (OSError, ValueError) as error:
        messagebox.showerror("שגיאה", f"לא ניתן לטעון את הקובץ:\n{error}")


# -----------------------------
# חלונית Modal לניהול מלאי
# -----------------------------

def open_ingredients_manager():
    global user_ingredients

    window = tk.Toplevel(root)
    window.title("ניהול המצרכים")
    window.configure(bg=BG)
    window.geometry("620x570")
    window.transient(root)
    window.grab_set()

    tk.Label(
        window, text="ניהול המצרכים בבית", font=("Arial", 18, "bold"),
        bg=BG, fg=BROWN
    ).pack(pady=12)

    form = tk.Frame(window, bg=BG)
    form.pack(fill="x", padx=18)

    name_var = tk.StringVar()
    amount_var = tk.StringVar()
    unit_var = tk.StringVar()
    unlimited_var = tk.BooleanVar(value=False)
    editing_index = None

    tk.Label(form, text="שם המצרך", bg=BG).grid(row=0, column=0, padx=5)
    tk.Label(form, text="כמות", bg=BG).grid(row=0, column=1, padx=5)
    tk.Label(form, text="יחידת מידה", bg=BG).grid(row=0, column=2, padx=5)

    tk.Entry(form, textvariable=name_var, width=19).grid(row=1, column=0, padx=5)
    amount_entry = tk.Entry(form, textvariable=amount_var, width=10)
    amount_entry.grid(row=1, column=1, padx=5)
    unit_entry = tk.Entry(form, textvariable=unit_var, width=14)
    unit_entry.grid(row=1, column=2, padx=5)

    def toggle_unlimited_fields():
        state = "disabled" if unlimited_var.get() else "normal"
        amount_entry.config(state=state)
        unit_entry.config(state=state)
        if unlimited_var.get():
            amount_var.set("")
            unit_var.set("")

    tk.Checkbutton(
        form, text="ללא הגבלה", variable=unlimited_var,
        command=toggle_unlimited_fields, bg=BG
    ).grid(row=2, column=0, columnspan=3, sticky="e", padx=5, pady=5)

    listing = tk.Listbox(window, font=("Arial", 11), height=13, exportselection=False)
    listing.pack(fill="both", expand=True, padx=18, pady=12)

    def refresh_list(select_index=None):
        listing.delete(0, tk.END)
        for item in user_ingredients:
            label = (f"{item['name']} – ללא הגבלה" if item.get("unlimited", False)
                     else f"{item['name']} – {format_number(item['amount'])} {item['unit']}")
            listing.insert(tk.END, label)
        if select_index is not None and 0 <= select_index < len(user_ingredients):
            listing.selection_set(select_index)
            listing.activate(select_index)
            listing.see(select_index)

    def clear_form():
        nonlocal editing_index
        editing_index = None
        name_var.set("")
        amount_var.set("")
        unit_var.set("")
        unlimited_var.set(False)
        toggle_unlimited_fields()
        save_button.config(text="הוספת מצרך")

    def load_selected_for_edit():
        nonlocal editing_index
        selected = listing.curselection()
        if not selected:
            messagebox.showinfo("בחירה נדרשת", "בחרו מצרך לעריכה.", parent=window)
            return

        editing_index = selected[0]
        item = user_ingredients[editing_index]
        name_var.set(item["name"])
        unlimited_var.set(bool(item.get("unlimited", False)))
        if unlimited_var.get():
            amount_var.set("")
            unit_var.set("")
        else:
            amount_var.set(format_number(item["amount"]))
            unit_var.set(item["unit"])
        toggle_unlimited_fields()
        save_button.config(text="שמירת שינויים")

    def add_or_update_item():
        nonlocal editing_index
        try:
            item = validate_ingredient({
                "name": name_var.get(),
                "amount": amount_var.get(),
                "unit": unit_var.get(),
                "unlimited": unlimited_var.get(),
            })
        except ValueError as error:
            messagebox.showwarning("קלט לא תקין", str(error), parent=window)
            return

        if editing_index is None:
            user_ingredients.append(item)
            new_index = len(user_ingredients) - 1
        else:
            user_ingredients[editing_index] = item
            new_index = editing_index

        clear_form()
        refresh_list(select_index=new_index)

    def delete_item():
        nonlocal editing_index
        selected = listing.curselection()
        if not selected:
            messagebox.showinfo("בחירה נדרשת", "בחרו מצרך למחיקה.", parent=window)
            return
        deleted_index = selected[0]
        del user_ingredients[deleted_index]
        if editing_index == deleted_index:
            clear_form()
        elif editing_index is not None and editing_index > deleted_index:
            editing_index -= 1
        refresh_list()

    buttons = tk.Frame(window, bg=BG)
    buttons.pack(pady=5)
    save_button = tk.Button(
        buttons, text="הוספת מצרך", command=add_or_update_item, bg=GREEN,
        font=("Arial", 10, "bold"), padx=10
    )
    save_button.pack(side="left", padx=4)
    tk.Button(
        buttons, text="עריכת מצרך נבחר", command=load_selected_for_edit,
        bg=ORANGE, font=("Arial", 10, "bold"), padx=10
    ).pack(side="left", padx=4)
    tk.Button(
        buttons, text="ביטול עריכה", command=clear_form,
        font=("Arial", 10), padx=8
    ).pack(side="left", padx=4)
    tk.Button(
        buttons, text="מחיקת מצרך נבחר", command=delete_item, bg=ORANGE,
        font=("Arial", 10, "bold"), padx=10
    ).pack(side="left", padx=4)

    def close_and_save():
        try:
            save_ingredients()
        except OSError as error:
            messagebox.showerror("שגיאה בשמירה", str(error), parent=window)
            return
        on_inventory_changed()
        window.destroy()

    tk.Button(
        window, text="אישור ושמירה", command=close_and_save,
        bg=GREEN, font=("Arial", 12, "bold"), padx=18, pady=7
    ).pack(pady=10)

    refresh_list()
    window.protocol("WM_DELETE_WINDOW", close_and_save)


# -----------------------------
# חלונית Modal לניהול המרות
# -----------------------------

def open_conversions_manager():
    global conversions

    window = tk.Toplevel(root)
    window.title("ניהול המרות יחידות")
    window.configure(bg=BG)
    window.geometry("700x560")
    window.transient(root)
    window.grab_set()

    tk.Label(
        window, text="ניהול המרות יחידות", font=("Arial", 18, "bold"),
        bg=BG, fg=BROWN
    ).pack(pady=12)

    form = tk.Frame(window, bg=BG)
    form.pack(fill="x", padx=15)

    ingredient_var = tk.StringVar(value="הכל")
    from_var = tk.StringVar()
    amount_var = tk.StringVar()
    to_var = tk.StringVar()

    ingredient_names = ["הכל"] + list(dict.fromkeys(
        item["name"] for item in user_ingredients
    ))
    tk.Label(form, text="מצרך", bg=BG).grid(row=0, column=0, padx=4)
    tk.Label(form, text="יחידת מקור", bg=BG).grid(row=0, column=1, padx=4)
    tk.Label(form, text="כמות יעד", bg=BG).grid(row=0, column=2, padx=4)
    tk.Label(form, text="יחידת יעד", bg=BG).grid(row=0, column=3, padx=4)

    ingredient_box = ttk.Combobox(
        form, textvariable=ingredient_var, values=ingredient_names,
        state="readonly", width=15
    )
    ingredient_box.grid(row=1, column=0, padx=4, pady=5)
    tk.Entry(form, textvariable=from_var, width=13).grid(row=1, column=1, padx=4)
    tk.Entry(form, textvariable=amount_var, width=10).grid(row=1, column=2, padx=4)
    tk.Entry(form, textvariable=to_var, width=13).grid(row=1, column=3, padx=4)

    tk.Label(
        window,
        text="כל שורה מגדירה: יחידה אחת ממקור → הכמות והיחידה שמתקבלות.",
        bg=BG, fg=BROWN
    ).pack(pady=4)

    listing = tk.Listbox(window, font=("Arial", 11), height=14)
    listing.pack(fill="both", expand=True, padx=18, pady=12)

    def refresh_list():
        listing.delete(0, tk.END)
        for item in conversions:
            listing.insert(
                tk.END,
                f"{item['name']}: 1 {item['from_unit']} = "
                f"{format_number(item['amount'])} {item['unit']}"
            )

    def add_conversion():
        try:
            item = validate_conversion({
                "name": ingredient_var.get(),
                "from_unit": from_var.get(),
                "amount": amount_var.get(),
                "unit": to_var.get(),
            })
        except ValueError as error:
            messagebox.showwarning("קלט לא תקין", str(error), parent=window)
            return

        # אין לאפשר שתי הגדרות סותרות לאותו מצרך ולאותו זוג יחידות.
        duplicate = any(
            normalize_name(old["name"]) == normalize_name(item["name"])
            and normalize_name(old["from_unit"]) == normalize_name(item["from_unit"])
            and normalize_name(old["unit"]) == normalize_name(item["unit"])
            for old in conversions
        )
        if duplicate:
            messagebox.showwarning(
                "המרה קיימת", "כבר קיימת המרה זהה. מחקו אותה לפני הוספת חדשה.",
                parent=window
            )
            return

        conversions.append(item)
        from_var.set("")
        amount_var.set("")
        to_var.set("")
        refresh_list()

    def delete_conversion():
        selected = listing.curselection()
        if not selected:
            messagebox.showinfo("בחירה נדרשת", "בחרו המרה למחיקה.", parent=window)
            return
        del conversions[selected[0]]
        refresh_list()

    buttons = tk.Frame(window, bg=BG)
    buttons.pack(pady=5)
    tk.Button(
        buttons, text="הוספת המרה", command=add_conversion, bg=GREEN,
        font=("Arial", 10, "bold"), padx=12
    ).pack(side="left", padx=5)
    tk.Button(
        buttons, text="מחיקת המרה נבחרת", command=delete_conversion, bg=ORANGE,
        font=("Arial", 10, "bold"), padx=12
    ).pack(side="left", padx=5)

    def close_and_save():
        try:
            save_conversions()
        except OSError as error:
            messagebox.showerror("שגיאה בשמירה", str(error), parent=window)
            return
        refresh_categories()
        window.destroy()

    tk.Button(
        window, text="אישור ושמירה", command=close_and_save,
        bg=GREEN, font=("Arial", 12, "bold"), padx=18, pady=7
    ).pack(pady=10)

    refresh_list()
    window.protocol("WM_DELETE_WINDOW", close_and_save)


# -----------------------------
# ממשק ראשי
# -----------------------------

root = tk.Tk()
root.title("What's in My Kitchen?")
root.geometry("900x790")
root.configure(bg=BG)

title = tk.Label(
    root, text="What's in My Kitchen? 🍳",
    font=("Arial", 24, "bold"), bg=BG, fg=BROWN
)
title.pack(pady=15)

subtitle = tk.Label(
    root, text="נמצא לך את המתכון המושלם לפי המצרכים שיש בבית",
    font=("Arial", 12), bg=BG
)
subtitle.pack(pady=5)

management_frame = tk.Frame(root, bg=BG)
management_frame.pack(fill="x", padx=25, pady=(12, 5))

tk.Button(
    management_frame, text="🥕 ניהול המצרכים",
    command=open_ingredients_manager, font=("Arial", 11, "bold"),
    bg=GREEN, padx=12, pady=7
).pack(side="right", padx=5)

tk.Button(
    management_frame, text="⚖️ ניהול המרות",
    command=open_conversions_manager, font=("Arial", 11, "bold"),
    bg=ORANGE, padx=12, pady=7
).pack(side="right", padx=5)

tk.Button(
    management_frame, text="📁 העלאת קובץ מצרכים",
    command=upload_ingredients, font=("Arial", 11, "bold"),
    bg=ORANGE, padx=12, pady=7
).pack(side="left", padx=5)

ingredients_label = tk.Label(
    root, text="עדיין לא הוזנו מצרכים", bg=BG, wraplength=830,
    justify="right", font=("Arial", 10)
)
ingredients_label.pack(pady=8, padx=20)

filters_container = tk.Frame(root, bg=BG)
filters_container.pack(fill="x", padx=25, pady=10)

mode_var = tk.StringVar(value="exact")
mode_frame = tk.LabelFrame(
    filters_container, text="איזה סוג חיפוש תרצו?",
    font=("Arial", 12, "bold"), bg=BG, padx=10, pady=10
)
mode_frame.pack(side="left", fill="both", expand=True, padx=5, pady=5)

tk.Radiobutton(
    mode_frame, text="יש לי את כל המצרכים", variable=mode_var,
    value="exact", command=lambda: refresh_categories(),
    bg=BG, anchor="e"
).pack(anchor="e", pady=5)

tk.Radiobutton(
    mode_frame, text="✨ כמעט מוכנים!", variable=mode_var,
    value="almost", command=lambda: refresh_categories(),
    bg=BG, anchor="e"
).pack(anchor="e", pady=5)

preferences_frame = tk.LabelFrame(
    filters_container, text="העדפות תזונתיות וכשרות",
    font=("Arial", 12, "bold"), bg=BG, padx=10, pady=10
)
preferences_frame.pack(side="left", fill="both", expand=True, padx=5, pady=5)

vegan_var = tk.BooleanVar()
gluten_var = tk.BooleanVar()
kosher_var = tk.StringVar(value="הכל")

tk.Checkbutton(
    preferences_frame, text="טבעוני", variable=vegan_var,
    command=refresh_categories, bg=BG, anchor="e"
).pack(anchor="e", pady=3)

tk.Checkbutton(
    preferences_frame, text="ללא גלוטן", variable=gluten_var,
    command=refresh_categories, bg=BG, anchor="e"
).pack(anchor="e", pady=3)

tk.Label(preferences_frame, text="סוג כשרות:", bg=BG).pack(anchor="e", pady=3)
kosher_box = ttk.Combobox(
    preferences_frame, textvariable=kosher_var,
    values=["הכל", "חלבי", "בשרי", "פרווה"],
    state="readonly", width=15
)
kosher_box.pack(anchor="e", pady=5)
kosher_box.bind("<<ComboboxSelected>>", lambda _event: refresh_categories())

category_frame = tk.LabelFrame(
    filters_container, text="מה מתחשק לכם לאכול?",
    font=("Arial", 12, "bold"), bg=BG, padx=10, pady=10
)
category_frame.pack(side="left", fill="both", expand=True, padx=5, pady=5)

category_var = tk.StringVar()
category_box = ttk.Combobox(
    category_frame, textvariable=category_var, state="readonly", width=20
)
category_box.pack(fill="x", pady=10)

category_status = tk.Label(category_frame, text="", bg=BG, wraplength=180)
category_status.pack(pady=3)

tk.Button(
    root, text="🔍 מצא לי מתכונים!", command=search_recipes,
    font=("Arial", 13, "bold"), bg=GREEN, padx=20, pady=8
).pack(pady=10)

results_frame = tk.LabelFrame(
    root, text="המתכונים שמצאנו", font=("Arial", 12, "bold"),
    bg=BG, padx=10, pady=10
)
results_frame.pack(fill="both", expand=True, padx=25, pady=10)

results_list = tk.Listbox(results_frame, font=("Arial", 12), height=6)
results_list.pack(fill="x", pady=5)
results_list.bind("<<ListboxSelect>>", show_recipe)

details_text = tk.Text(
    results_frame, height=11, font=("Arial", 11), wrap="word"
)
details_text.pack(fill="both", expand=True, pady=5)


# -----------------------------
# אתחול
# -----------------------------

def initialize_data():
    load_recipes()
    load_conversions()

    if INGREDIENTS_FILE.exists():
        global user_ingredients
        try:
            user_ingredients = load_ingredients_file(INGREDIENTS_FILE)
        except (OSError, ValueError) as error:
            messagebox.showerror("שגיאה בטעינת מצרכים", str(error))
            user_ingredients = []

    update_ingredients_label()
    refresh_categories()


initialize_data()
root.mainloop()
