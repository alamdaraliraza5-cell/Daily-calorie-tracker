"""Simple Calorie Tracker for Pakistani meals (Streamlit + Groq)."""
import datetime as dt
import json
import os
import re
import uuid

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Calorie Tracker", page_icon="🥗", layout="centered")

# ---------- Look & feel (no fixed colours, so light and dark mode both work) ----------
st.markdown(
    """
<style>
div.stButton > button, div.stDownloadButton > button {
    width: 100%; padding: 0.8rem 1rem; font-size: 1.1rem; border-radius: 12px;
}
.stTabs [data-baseweb="tab"] { font-size: 1.05rem; padding: 0.8rem 0.9rem; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------- Constants ----------
MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]
ACTIVITY = {
    "Sedentary (little or no exercise)": 1.2,
    "Light (exercise 1-3 days/week)": 1.375,
    "Moderate (exercise 3-5 days/week)": 1.55,
    "Very active (exercise 6-7 days/week)": 1.725,
    "Extra active (hard exercise or physical job)": 1.9,
}
GOALS = {
    "Maintain weight": 0,
    "Gradual loss (about 0.4 kg/week)": -400,
    "Gradual gain (about 0.3 kg/week)": 300,
}
MIN_KCAL = {"Male": 1500, "Female": 1200}  # never recommend below this
MODEL = "llama-3.1-8b-instant"  # free Groq model; change here if Groq retires it
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

# name, portion, grams, kcal, protein g, carbs g, fat g  (approximate, per portion)
FOODS = [
    ("Roti (plain)", "1 medium", 40, 120, 3.5, 22, 2),
    ("Roti with ghee", "1 medium", 45, 155, 3.5, 22, 6),
    ("Paratha (plain)", "1 medium", 80, 260, 5, 33, 11),
    ("Aloo paratha", "1 medium", 120, 300, 6, 40, 12),
    ("Naan", "1 piece", 90, 260, 8, 45, 5),
    ("Chawal (boiled rice)", "1 cup cooked", 160, 205, 4.2, 45, 0.5),
    ("Chicken biryani", "1 plate", 300, 550, 24, 65, 20),
    ("Chicken pulao", "1 plate", 250, 400, 18, 52, 13),
    ("Khichdi", "1 plate", 250, 300, 10, 50, 7),
    ("Daal masoor", "1 katori", 150, 170, 9, 22, 5),
    ("Daal chana", "1 katori", 150, 200, 10, 25, 7),
    ("Chana masala", "1 katori", 150, 230, 10, 30, 8),
    ("Chicken salan", "1 katori", 150, 250, 20, 6, 16),
    ("Chicken karahi", "1 katori", 150, 280, 22, 5, 19),
    ("Beef qorma", "1 katori", 150, 340, 21, 7, 25),
    ("Nihari", "1 katori", 200, 400, 25, 8, 30),
    ("Haleem", "1 katori", 200, 260, 17, 25, 10),
    ("Seekh kabab", "1 piece", 60, 140, 10, 3, 10),
    ("Chapli kabab", "1 piece", 100, 250, 15, 7, 18),
    ("Shami kabab", "1 piece", 50, 110, 7, 6, 6),
    ("Chicken tikka", "2 pieces", 100, 160, 24, 3, 6),
    ("Aloo gobi", "1 katori", 150, 140, 3, 18, 6),
    ("Bhindi", "1 katori", 150, 120, 3, 11, 7),
    ("Aloo sabzi", "1 katori", 150, 170, 3, 24, 7),
    ("Saag", "1 katori", 150, 150, 6, 9, 10),
    ("Dahi (yogurt)", "1 katori", 100, 60, 3.5, 4.7, 3.3),
    ("Raita", "1 katori", 100, 55, 3, 5, 2.5),
    ("Lassi (sweet)", "1 glass", 250, 200, 7, 32, 5),
    ("Milk", "1 glass", 250, 150, 8, 12, 8),
    ("Chai (milk + sugar)", "1 cup", 150, 70, 2, 10, 2.5),
    ("Chai (milk, no sugar)", "1 cup", 150, 40, 2, 3, 2.5),
    ("Egg (boiled)", "1 egg", 50, 78, 6.3, 0.6, 5.3),
    ("Egg (fried)", "1 egg", 46, 90, 6, 0.4, 7),
    ("Omelette", "2 eggs", 110, 200, 13, 1, 16),
    ("Puri", "1 piece", 40, 150, 3, 17, 8),
    ("Suji halwa", "1 katori", 100, 350, 4, 45, 17),
    ("Samosa", "1 piece", 60, 200, 4, 22, 11),
    ("Pakora", "4 pieces", 60, 180, 4, 16, 11),
    ("Chicken shawarma roll", "1 roll", 200, 400, 22, 38, 17),
    ("Bread slice", "1 slice", 30, 80, 2.7, 15, 1),
    ("Oats cooked in milk", "1 bowl", 200, 200, 8, 28, 6),
    ("Apple", "1 medium", 180, 95, 0.5, 25, 0.3),
    ("Banana", "1 medium", 120, 105, 1.3, 27, 0.4),
    ("Mango", "1 cup sliced", 165, 100, 1.4, 25, 0.6),
    ("Malta / orange", "1 medium", 130, 62, 1.2, 15, 0.2),
    ("Dates (khajoor)", "3 small", 25, 70, 0.6, 19, 0.1),
    ("Peanuts", "1 handful", 28, 160, 7, 5, 14),
    ("Almonds", "10 pieces", 12, 70, 2.5, 2.6, 6),
    ("Kheer", "1 katori", 100, 160, 4, 26, 4),
    ("Gulab jamun", "1 piece", 40, 150, 2, 22, 6),
    ("Cold drink", "1 can (330 ml)", 330, 140, 0, 35, 0),
]

CF_DEFAULTS = {
    "cf_name": "", "cf_portion": "1 serving", "cf_grams": 100.0,
    "cf_kcal": 0.0, "cf_p": 0.0, "cf_c": 0.0, "cf_f": 0.0,
}


# ---------- Storage (data stays after the app is closed) ----------
def clean_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", name.strip())[:30]


def data_path(name: str) -> str:
    return os.path.join(DATA_DIR, clean_name(name) + ".json")


def empty_data() -> dict:
    return {"profile": {}, "custom_foods": [], "log": {}}


def load_data(name: str) -> dict:
    path = data_path(name)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                d = json.load(f)
            for k, v in empty_data().items():
                d.setdefault(k, v)
            return d
        except (json.JSONDecodeError, OSError):
            pass
    return empty_data()


def save_data() -> None:
    with open(data_path(st.session_state.user), "w", encoding="utf-8") as f:
        json.dump(st.session_state.data, f, indent=2)


# ---------- Groq AI (optional: app works without a key) ----------
def get_client():
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        try:
            key = st.secrets["GROQ_API_KEY"]
        except Exception:
            key = None
    if not key:
        return None
    from groq import Groq
    return Groq(api_key=key)


def ask_ai(prompt: str, system: str, json_mode: bool = False):
    client = get_client()
    if client is None:
        return None
    try:
        extra = {"response_format": {"type": "json_object"}} if json_mode else {}
        r = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=500,
            **extra,
        )
        return r.choices[0].message.content
    except Exception:
        return None


KIND_SYSTEM = (
    "You are a kind, encouraging nutrition helper for people in Pakistan. "
    "Never shame, scold or use guilt. Keep answers short and simple. "
    "You give general information only, not medical advice."
)
AI_MISSING = "AI is not set up yet. Add GROQ_API_KEY in the app's Secrets (see the guide)."


# ---------- Calculations ----------
def today() -> dt.date:
    # Pakistan time (UTC+5), so the day changes at local midnight
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5)).date()


def calc_target(p: dict):
    """Return (result, reason). result is None when no target is allowed."""
    if not p:
        return None, "no_profile"
    if p["age"] < 18:
        return None, "safety"
    if p.get("special"):
        return None, "safety"
    male = p["sex"] == "Male"
    w, h, age = p["weight"], p["height_cm"], p["age"]
    bmr = 10 * w + 6.25 * h - 5 * age + (5 if male else -161)
    factor = ACTIVITY[p["activity"]]
    tdee = bmr * factor
    adj = GOALS[p["goal"]]
    raw = tdee + adj
    floor = MIN_KCAL[p["sex"]]
    target = max(raw, floor)
    return {
        "bmr": bmr, "factor": factor, "tdee": tdee, "adj": adj, "raw": raw,
        "floor": floor, "target": round(target), "raised": raw < floor, "male": male,
        "w": w, "h": h, "age": age,
    }, None


def entries_for(d: dt.date) -> list:
    return st.session_state.data["log"].get(d.isoformat(), [])


def totals(entries: list) -> dict:
    t = {"kcal": 0.0, "p": 0.0, "c": 0.0, "f": 0.0}
    for e in entries:
        for k in t:
            t[k] += e[k] * e["servings"]
    return t


def all_foods() -> dict:
    foods = {n: dict(portion=po, grams=g, kcal=k, p=p, c=c, f=f) for n, po, g, k, p, c, f in FOODS}
    for cf in st.session_state.data["custom_foods"]:
        foods[cf["name"] + " (mine)"] = {k: cf[k] for k in ("portion", "grams", "kcal", "p", "c", "f")}
    return foods


# ---------- Callbacks for the "My foods" form ----------
def ai_estimate_cb():
    s = st.session_state
    if not s.cf_name.strip():
        s.cf_msg = "Type the food name first."
        return
    if get_client() is None:
        s.cf_msg = AI_MISSING
        return
    out = ask_ai(
        f"Estimate nutrition for one portion of: {s.cf_name} ({s.cf_portion}). "
        'Reply only as JSON: {"grams":number,"kcal":number,"protein":number,"carbs":number,"fat":number}',
        KIND_SYSTEM,
        json_mode=True,
    )
    try:
        j = json.loads(out)
        s.cf_grams = float(j["grams"])
        s.cf_kcal = float(j["kcal"])
        s.cf_p = float(j["protein"])
        s.cf_c = float(j["carbs"])
        s.cf_f = float(j["fat"])
        s.cf_msg = "AI estimate filled in. It is only a guess, so please check and edit the numbers."
    except Exception:
        s.cf_msg = "Could not get an estimate. Please type the numbers yourself."


def save_custom_cb():
    s = st.session_state
    name = s.cf_name.strip()
    if not name:
        s.cf_msg = "Please enter a food name."
        return
    s.data["custom_foods"].append({
        "name": name, "portion": s.cf_portion.strip() or "1 serving",
        "grams": s.cf_grams, "kcal": s.cf_kcal, "p": s.cf_p, "c": s.cf_c, "f": s.cf_f,
    })
    save_data()
    for k, v in CF_DEFAULTS.items():
        s[k] = v
    s.cf_msg = f"Saved “{name}”. You can now pick it in the Food log."


# ---------- Sidebar: profile name + backup ----------
st.sidebar.title("🥗 Calorie Tracker")
user_in = st.sidebar.text_input("Profile name", value="me", help="Letters and numbers only.")
user = clean_name(user_in)
if not user:
    st.warning("Please type a profile name in the sidebar (letters or numbers).")
    st.stop()
if st.session_state.get("user") != user:
    st.session_state.user = user
    st.session_state.data = load_data(user)
for k, v in CF_DEFAULTS.items():
    st.session_state.setdefault(k, v)
st.session_state.setdefault("cf_msg", "")
data = st.session_state.data

st.sidebar.divider()
st.sidebar.caption("Backup (recommended: free hosting can reset saved files)")
st.sidebar.download_button(
    "⬇️ Download my data", json.dumps(data, indent=2), file_name=f"calorie_{user}.json", mime="application/json"
)
up = st.sidebar.file_uploader("Restore from backup", type="json")
if up is not None and st.sidebar.button("♻️ Restore now"):
    try:
        restored = json.load(up)
        for k, v in empty_data().items():
            restored.setdefault(k, v)
        st.session_state.data = restored
        save_data()
        st.rerun()
    except Exception:
        st.sidebar.error("That file could not be read.")
st.sidebar.caption("General information only, not medical advice.")

# ---------- Tabs ----------
tab_dash, tab_log, tab_foods, tab_profile = st.tabs(["📊 Dashboard", "🍽️ Food log", "➕ My foods", "👤 Profile"])

result, reason = calc_target(data["profile"])

# ===== Profile =====
with tab_profile:
    st.subheader("Your profile")
    p = data["profile"]
    age = st.number_input("Age (years)", 10, 100, int(p.get("age", 25)))
    sex = st.radio("Sex", ["Male", "Female"], index=0 if p.get("sex", "Male") == "Male" else 1, horizontal=True)
    unit = st.radio("Height unit", ["cm", "ft / in"], horizontal=True)
    saved_h = float(p.get("height_cm", 165))
    if unit == "cm":
        height_cm = st.number_input("Height (cm)", 100.0, 230.0, saved_h, 1.0)
    else:
        total_in = saved_h / 2.54
        c1, c2 = st.columns(2)
        ft = c1.number_input("Feet", 3, 7, int(total_in // 12))
        inch = c2.number_input("Inches", 0, 11, int(round(total_in % 12)) % 12)
        height_cm = (ft * 12 + inch) * 2.54
    weight = st.number_input("Weight (kg)", 25.0, 250.0, float(p.get("weight", 65.0)), 0.5)
    act_keys = list(ACTIVITY)
    activity = st.selectbox("Activity level", act_keys, index=act_keys.index(p["activity"]) if p.get("activity") in act_keys else 0)
    goal_keys = list(GOALS)
    goal = st.selectbox("Goal", goal_keys, index=goal_keys.index(p["goal"]) if p.get("goal") in goal_keys else 0)
    special = st.checkbox("I am pregnant or breastfeeding", value=bool(p.get("special", False)))

    if st.button("💾 Save profile", type="primary"):
        data["profile"] = {
            "age": int(age), "sex": sex, "height_cm": float(height_cm), "weight": float(weight),
            "activity": activity, "goal": goal, "special": special,
        }
        save_data()
        st.success("Profile saved.")
        st.rerun()

    st.divider()
    st.subheader("Your daily target, step by step")
    if reason == "safety":
        st.info(
            "For your safety, this app does not set calorie targets for people under 18, or during pregnancy "
            "or breastfeeding. Please speak with a doctor or a registered dietitian. "
            "You can still use the food log to record your meals."
        )
    elif reason == "no_profile":
        st.info("Fill in your profile and press Save to see your daily target.")
    else:
        r = result
        sex_term = "+ 5" if r["male"] else "− 161"
        st.markdown(
            f"""
**Step 1: Basal metabolic rate (Mifflin-St Jeor)**  
`10 × {r['w']:g} + 6.25 × {r['h']:.0f} − 5 × {r['age']} {sex_term} = {r['bmr']:.0f} kcal`

**Step 2: Multiply by your activity factor**  
`{r['bmr']:.0f} × {r['factor']} = {r['tdee']:.0f} kcal` (maintenance)

**Step 3: Adjust for your goal**  
`{r['tdee']:.0f} {r['adj']:+d} = {r['raw']:.0f} kcal`

**Your daily target: {r['target']} kcal**
"""
        )
        if r["raised"]:
            st.info(
                f"The result was below the safe minimum, so your target is set to {r['floor']} kcal. "
                "Eating less than this is not recommended without a doctor's advice."
            )
        if st.button("✨ Explain this in simple words (AI)"):
            txt = ask_ai(
                f"Explain in 4 short friendly sentences how a daily target of {r['target']} kcal was worked out "
                f"(BMR {r['bmr']:.0f}, activity factor {r['factor']}, goal adjustment {r['adj']}).",
                KIND_SYSTEM,
            )
            st.write(txt if txt else AI_MISSING)

# ===== Food log =====
with tab_log:
    st.subheader("Food log")
    day = st.date_input("Date", today(), max_value=today())
    foods = all_foods()

    st.markdown("**Add food**")
    meal = st.selectbox("Meal", MEALS)
    choice = st.selectbox(
        "Food (type to search)", list(foods),
        format_func=lambda n: f"{n} — {foods[n]['portion']} ({foods[n]['kcal']:g} kcal)",
    )
    servings = st.number_input("Number of portions", 0.25, 20.0, 1.0, 0.25)
    f = foods[choice]
    st.caption(
        f"{f['kcal'] * servings:.0f} kcal · Protein {f['p'] * servings:.1f} g · "
        f"Carbs {f['c'] * servings:.1f} g · Fat {f['f'] * servings:.1f} g"
    )
    if st.button("➕ Add to log", type="primary"):
        data["log"].setdefault(day.isoformat(), []).append({
            "id": uuid.uuid4().hex[:8], "meal": meal, "name": choice, "portion": f["portion"],
            "servings": float(servings), "kcal": f["kcal"], "p": f["p"], "c": f["c"], "f": f["f"],
        })
        save_data()
        st.rerun()

    st.divider()
    day_list = entries_for(day)
    if not day_list:
        st.info("Nothing logged for this day yet. Add your first meal above.")
    for m in MEALS:
        items = [e for e in day_list if e["meal"] == m]
        if not items:
            continue
        st.markdown(f"### {m} · {sum(e['kcal'] * e['servings'] for e in items):.0f} kcal")
        for e in items:
            label = f"{e['name']} — {e['servings']:g} × {e['portion']} · {e['kcal'] * e['servings']:.0f} kcal"
            with st.expander(label):
                new_s = st.number_input("Portions", 0.25, 20.0, float(e["servings"]), 0.25, key=f"s_{e['id']}")
                new_m = st.selectbox("Meal", MEALS, index=MEALS.index(e["meal"]), key=f"m_{e['id']}")
                a, b = st.columns(2)
                if a.button("💾 Save changes", key=f"sv_{e['id']}"):
                    e["servings"], e["meal"] = float(new_s), new_m
                    save_data()
                    st.rerun()
                if b.button("🗑️ Delete", key=f"dl_{e['id']}"):
                    data["log"][day.isoformat()] = [x for x in day_list if x["id"] != e["id"]]
                    save_data()
                    st.rerun()

# ===== My foods =====
with tab_foods:
    st.subheader("Add your own food")
    st.text_input("Food name", key="cf_name", placeholder="e.g. Ammi's aloo keema")
    st.text_input("Portion description", key="cf_portion")
    st.number_input("Grams per portion", min_value=0.0, step=10.0, key="cf_grams")
    st.number_input("Calories (kcal)", min_value=0.0, step=10.0, key="cf_kcal")
    c1, c2, c3 = st.columns(3)
    c1.number_input("Protein (g)", min_value=0.0, step=1.0, key="cf_p")
    c2.number_input("Carbs (g)", min_value=0.0, step=1.0, key="cf_c")
    c3.number_input("Fat (g)", min_value=0.0, step=1.0, key="cf_f")
    st.button("✨ Estimate with AI", on_click=ai_estimate_cb)
    st.button("💾 Save my food", type="primary", on_click=save_custom_cb)
    if st.session_state.cf_msg:
        st.info(st.session_state.cf_msg)

    if data["custom_foods"]:
        st.divider()
        st.markdown("**Your saved foods**")
        for i, cf in enumerate(data["custom_foods"]):
            a, b = st.columns([4, 1])
            a.write(f"{cf['name']} — {cf['portion']} · {cf['kcal']:g} kcal")
            if b.button("🗑️", key=f"delcf_{i}"):
                data["custom_foods"].pop(i)
                save_data()
                st.rerun()

# ===== Dashboard =====
with tab_dash:
    st.subheader(f"Today · {today().strftime('%A, %d %B')}")
    t = totals(entries_for(today()))
    if result:
        target = result["target"]
        remaining = target - t["kcal"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Eaten", f"{t['kcal']:.0f}")
        c2.metric("Target", f"{target}")
        c3.metric("Remaining", f"{max(remaining, 0):.0f}")
        st.progress(min(t["kcal"] / target, 1.0))
        if t["kcal"] == 0:
            st.write("Nothing logged yet today. Add a meal whenever you are ready.")
        elif remaining >= 0:
            st.write(f"You have about {remaining:.0f} kcal left today. You are doing well. 🌿")
        else:
            st.write("You are a little above today's target. That is completely okay. Tomorrow is a fresh start. 🌱")
    else:
        st.metric("Eaten today (kcal)", f"{t['kcal']:.0f}")
        if reason == "safety":
            st.info(
                "No calorie target is shown for people under 18, or during pregnancy or breastfeeding. "
                "Please check with a doctor or registered dietitian."
            )
        else:
            st.info("Add your details in the Profile tab to see your daily target.")

    st.markdown("**Macros today**")
    m1, m2, m3 = st.columns(3)
    m1.metric("Protein", f"{t['p']:.0f} g")
    m2.metric("Carbs", f"{t['c']:.0f} g")
    m3.metric("Fat", f"{t['f']:.0f} g")
    if t["kcal"] > 0:
        split = pd.DataFrame(
            {"kcal": [t["p"] * 4, t["c"] * 4, t["f"] * 9]}, index=["Protein", "Carbs", "Fat"]
        )
        st.bar_chart(split)

    st.markdown("**Last 7 days**")
    days = [today() - dt.timedelta(days=i) for i in range(6, -1, -1)]
    trend = pd.DataFrame(
        {"Eaten": [totals(entries_for(d))["kcal"] for d in days]},
        index=[d.strftime("%d %b") for d in days],
    )
    if result:
        trend["Target"] = result["target"]
    st.line_chart(trend)

    if st.button("✨ Get a friendly tip (AI)"):
        tip = ask_ai(
            f"Today the person ate {t['kcal']:.0f} kcal, protein {t['p']:.0f} g, carbs {t['c']:.0f} g, "
            f"fat {t['f']:.0f} g, mostly Pakistani food. Give one short, kind, practical tip.",
            KIND_SYSTEM,
        )
        st.write(tip if tip else AI_MISSING)
