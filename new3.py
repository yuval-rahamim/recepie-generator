
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path


# -----------------------------
# הגדרות ראשוניות
# -----------------------------

root = tk.Tk()
root.title("What's in My Kitchen?")
root.geometry("850x750")
root.configure(bg="#FFF8EF")

recipes = []
user_ingredients = []
displayed_recipes = []


# -----------------------------
# טעינת מאגר המתכונים
# -----------------------------

def load_recipes():
    global recipes

    try:
        file_path = Path(__file__).with_name("recipes.txt")
        malformed_lines = []

        with open(file_path, "r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                parts = line.strip().split("|")

                if len(parts) != 7:
                    malformed_lines.append(line_number)
                    continue

                recipe = {
                    "name": parts[0],
                    "category": parts[1],
                    "ingredients": parts[2].split(","),
                    "vegan": parts[3] == "כן",
                    "gluten_free": parts[4] == "כן",
                    "kosher": parts[5],
                    "instructions": parts[6]
                }

                recipes.append(recipe)

        print(f"[recipes] Loaded {len(recipes)} recipes from {file_path}")
        if malformed_lines:
            print(f"[recipes] Skipped malformed lines: {malformed_lines}")
        if not recipes:
            print("[recipes] No recipes were loaded; check recipes.txt format.")

    except (OSError, UnicodeDecodeError) as error:
        print(f"[recipes] Could not load {file_path}: {error!r}")
        messagebox.showerror(
            "שגיאה",
            f"לא ניתן לטעון את הקובץ recipes.txt:\n{error}"
        )


# -----------------------------
# העלאת קובץ המצרכים
# -----------------------------

def upload_ingredients():
    global user_ingredients

    file_path = filedialog.askopenfilename(
        title="בחרו קובץ מצרכים",
        filetypes=[("Text files", "*.txt")]
    )

    if file_path == "":
        return

    try:
        with open(file_path, "r", encoding="utf-8-sig") as file:
            content = file.read()

        user_ingredients = [
            item.strip()
            for item in content.replace(",", "\n").splitlines()
            if item.strip()
        ]

        user_ingredients = list(dict.fromkeys(user_ingredients))
        print(
            f"[ingredients] Loaded {len(user_ingredients)} ingredients "
            f"from {file_path}: {user_ingredients}"
        )

        ingredients_label.config(
            text="המצרכים שנטענו: " + ", ".join(user_ingredients)
        )

        refresh_categories()

        messagebox.showinfo(
            "הצלחה",
            f"קובץ המצרכים נטען בהצלחה ({len(user_ingredients)} מצרכים)."
        )

    except (OSError, UnicodeDecodeError) as error:
        print(f"[ingredients] Could not read {file_path}: {error!r}")
        messagebox.showerror(
            "שגיאה",
            "לא ניתן לקרוא את הקובץ: " + str(error)
        )


# -----------------------------
# בדיקת המצרכים החסרים
# -----------------------------

def check_ingredients(recipe):
    missing = []

    for ingredient in recipe["ingredients"]:
        if ingredient.strip() not in user_ingredients:
            missing.append(ingredient.strip())

    return missing


# -----------------------------
# בדיקת העדפות המשתמש
# -----------------------------

def check_preferences(recipe):

    if vegan_var.get() and not recipe["vegan"]:
        return False

    if gluten_var.get() and not recipe["gluten_free"]:
        return False

    selected_kosher = kosher_var.get()

    if selected_kosher != "הכל":
        if recipe["kosher"] != selected_kosher:
            return False

    return True


# -----------------------------
# מציאת המתכונים המתאימים
# -----------------------------

def get_matching_recipes(debug=False):

    matching = []

    for recipe in recipes:

        if not check_preferences(recipe):
            if debug:
                print(
                    f"[search] Excluded {recipe['name']!r}: "
                    "does not match the selected preferences."
                )
            continue

        missing = check_ingredients(recipe)

        if mode_var.get() == "exact":
            if len(missing) == 0:
                matching.append(recipe)
            elif debug:
                print(
                    f"[search] Excluded {recipe['name']!r}: "
                    f"missing {missing} (exact mode)."
                )

        else:
            if len(missing) <= 2:
                matching.append(recipe)
            elif debug:
                print(
                    f"[search] Excluded {recipe['name']!r}: "
                    f"missing {missing} (more than two ingredients)."
                )

    return matching


# -----------------------------
# עדכון הקטגוריות האפשריות
# -----------------------------

def refresh_categories():

    matching = get_matching_recipes()

    available_categories = []

    for recipe in matching:
        category = recipe["category"]

        if category not in available_categories:
            available_categories.append(category)

    category_box["values"] = available_categories

    if category_var.get() not in available_categories:
        if available_categories:
            category_var.set(available_categories[0])
        else:
            category_var.set("")

    if not available_categories:
        category_status.config(
            text="אין כרגע קטגוריות מתאימות לבחירה"
        )
    else:
        category_status.config(
            text="נמצאו קטגוריות מתאימות!"
        )


# -----------------------------
# חיפוש והצגת מתכונים
# -----------------------------

def search_recipes():

    global displayed_recipes

    category = category_var.get()
    print(
        f"[search] Starting: recipes={len(recipes)}, "
        f"ingredients={user_ingredients}, mode={mode_var.get()!r}, "
        f"category={category!r}, vegan={vegan_var.get()}, "
        f"gluten_free={gluten_var.get()}, kosher={kosher_var.get()!r}"
    )

    if not user_ingredients:
        print("[search] No ingredients loaded; upload an ingredients file first.")
        messagebox.showwarning(
            "שימו לב",
            "יש להעלות קודם קובץ מצרכים."
        )
        return

    if category == "":
        print("[search] No category is available for the current filters.")
        messagebox.showinfo(
            "אין תוצאות",
            "לא נמצאו קטגוריות מתאימות.\nבדקו את המצרכים וההעדפות שבחרתם."
        )
        return

    matching = get_matching_recipes(debug=True)

    displayed_recipes = []

    for recipe in matching:
        if recipe["category"] == category:
            displayed_recipes.append(recipe)

    results_list.delete(0, tk.END)
    details_text.delete("1.0", tk.END)

    if not displayed_recipes:
        print(
            f"[search] No recipes found in category {category!r}; "
            f"matching categories: {[recipe['category'] for recipe in matching]}"
        )
        results_list.insert(
            tk.END,
            "לא נמצאו מתכונים מתאימים."
        )
        return

    print(
        f"[search] Found {len(displayed_recipes)} recipe(s): "
        f"{[recipe['name'] for recipe in displayed_recipes]}"
    )
    for recipe in displayed_recipes:

        missing = check_ingredients(recipe)

        if len(missing) == 0:
            text = recipe["name"] + " ✓"
        else:
            text = (
                recipe["name"]
                + " - חסרים "
                + str(len(missing))
                + " מצרכים"
            )

        results_list.insert(tk.END, text)


# -----------------------------
# הצגת פרטי מתכון
# -----------------------------

def show_recipe(event):

    selection = results_list.curselection()

    if not selection:
        return

    index = selection[0]

    if index >= len(displayed_recipes):
        return

    recipe = displayed_recipes[index]

    missing = check_ingredients(recipe)

    details_text.delete("1.0", tk.END)

    details_text.insert(
        tk.END,
        "🍽️ " + recipe["name"] + "\n\n"
    )

    details_text.insert(
        tk.END,
        "קטגוריה: " + recipe["category"] + "\n"
    )

    details_text.insert(
        tk.END,
        "סוג כשרות: " + recipe["kosher"] + "\n"
    )

    details_text.insert(
        tk.END,
        "טבעוני: " + str(recipe["vegan"]) + "\n"
    )

    details_text.insert(
        tk.END,
        "ללא גלוטן: " + str(recipe["gluten_free"]) + "\n\n"
    )

    details_text.insert(
        tk.END,
        "מצרכים:\n"
    )

    for ingredient in recipe["ingredients"]:
        details_text.insert(
            tk.END,
            "• " + ingredient + "\n"
        )

    if missing:
        details_text.insert(
            tk.END,
            "\n⚠️ מצרכים שחסרים לך:\n"
        )

        for ingredient in missing:
            details_text.insert(
                tk.END,
                "• " + ingredient + "\n"
            )
    else:
        details_text.insert(
            tk.END,
            "\n✓ יש לך את כל המצרכים!\n"
        )

    details_text.insert(
        tk.END,
        "\nהוראות הכנה:\n"
        + recipe["instructions"]
    )


# -----------------------------
# ממשק גרפי
# -----------------------------

title = tk.Label(
    root,
    text="What's in My Kitchen? 🍳",
    font=("Arial", 24, "bold"),
    bg="#FFF8EF",
    fg="#9C5B32"
)
title.pack(pady=15)


subtitle = tk.Label(
    root,
    text="נמצא לך את המתכון המושלם לפי המצרכים שיש בבית",
    font=("Arial", 12),
    bg="#FFF8EF"
)
subtitle.pack(pady=5)


# העלאת מצרכים

upload_button = tk.Button(
    root,
    text="📁 העלאת קובץ מצרכים",
    command=upload_ingredients,
    font=("Arial", 12, "bold"),
    bg="#E6B77A",
    padx=15,
    pady=8
)
upload_button.pack(pady=10)


ingredients_label = tk.Label(
    root,
    text="עדיין לא הועלה קובץ מצרכים",
    bg="#FFF8EF",
    wraplength=750
)
ingredients_label.pack(pady=5)




filters_container = tk.Frame(
    root,
    bg="#FFF8EF"
)

filters_container.pack(
    fill="x",
    padx=25,
    pady=10
)


# ==========================================
# SEARCH MODE
# ==========================================

mode_var = tk.StringVar(value="exact")

mode_frame = tk.LabelFrame(
    filters_container,
    text="איזה סוג חיפוש תרצו?",
    font=("Arial", 12, "bold"),
    bg="#FFF8EF",
    padx=10,
    pady=10
)

mode_frame.pack(
    side="left",
    fill="both",
    expand=True,
    padx=5,
    pady=5
)


tk.Radiobutton(
    mode_frame,
    text="יש לי את כל המצרכים",
    variable=mode_var,
    value="exact",
    command=refresh_categories,
    bg="#FFF8EF",
    anchor="e"
).pack(anchor="e", pady=5)


tk.Radiobutton(
    mode_frame,
    text="✨ כמעט מוכנים!",
    variable=mode_var,
    value="almost",
    command=refresh_categories,
    bg="#FFF8EF",
    anchor="e"
).pack(anchor="e", pady=5)


# ==========================================
# DIETARY PREFERENCES
# ==========================================

preferences_frame = tk.LabelFrame(
    filters_container,
    text="העדפות תזונתיות וכשרות",
    font=("Arial", 12, "bold"),
    bg="#FFF8EF",
    padx=10,
    pady=10
)

preferences_frame.pack(
    side="left",
    fill="both",
    expand=True,
    padx=5,
    pady=5
)


vegan_var = tk.BooleanVar()
gluten_var = tk.BooleanVar()
kosher_var = tk.StringVar(value="הכל")


tk.Checkbutton(
    preferences_frame,
    text="טבעוני",
    variable=vegan_var,
    command=refresh_categories,
    bg="#FFF8EF",
    anchor="e"
).pack(anchor="e", pady=3)


tk.Checkbutton(
    preferences_frame,
    text="ללא גלוטן",
    variable=gluten_var,
    command=refresh_categories,
    bg="#FFF8EF",
    anchor="e"
).pack(anchor="e", pady=3)


tk.Label(
    preferences_frame,
    text="סוג כשרות:",
    bg="#FFF8EF"
).pack(anchor="e", pady=3)


kosher_box = ttk.Combobox(
    preferences_frame,
    textvariable=kosher_var,
    values=["הכל", "חלבי", "בשרי", "פרווה"],
    state="readonly",
    width=15
)

kosher_box.pack(anchor="e", pady=5)

kosher_box.bind(
    "<<ComboboxSelected>>",
    lambda event: refresh_categories()
)


# ==========================================
# CATEGORY SELECTION
# ==========================================

category_frame = tk.LabelFrame(
    filters_container,
    text="מה מתחשק לכם לאכול?",
    font=("Arial", 12, "bold"),
    bg="#FFF8EF",
    padx=10,
    pady=10
)

category_frame.pack(
    side="left",
    fill="both",
    expand=True,
    padx=5,
    pady=5
)


category_var = tk.StringVar()

category_box = ttk.Combobox(
    category_frame,
    textvariable=category_var,
    state="readonly",
    width=20
)

category_box.pack(
    fill="x",
    pady=10
)


search_button = tk.Button(
    root,
    text="🔍 מצא לי מתכונים!",
    command=search_recipes,
    font=("Arial", 13, "bold"),
    bg="#A8C69F",
    padx=20,
    pady=8
)
search_button.pack(pady=10)


# הצגת תוצאות

results_frame = tk.LabelFrame(
    root,
    text="המתכונים שמצאנו",
    font=("Arial", 12, "bold"),
    bg="#FFF8EF",
    padx=10,
    pady=10
)
results_frame.pack(fill="both", expand=True, padx=25, pady=10)


results_list = tk.Listbox(
    results_frame,
    font=("Arial", 12),
    height=6
)
results_list.pack(fill="x", pady=5)

results_list.bind(
    "<<ListboxSelect>>",
    show_recipe
)


details_text = tk.Text(
    results_frame,
    height=10,
    font=("Arial", 11),
    wrap="word"
)
details_text.pack(fill="both", expand=True, pady=5)


# הפעלת התוכנית

load_recipes()

root.mainloop()
