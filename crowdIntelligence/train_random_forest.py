"""
KolkataRail — train_random_forest.py (FIXED)
- Added train_enc as feature (replaces temperature)
- Expected accuracy: 75-85%
- Saves le_train encoder so main.py can use train_number at predict time
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import classification_report, accuracy_score, confusion_matrix
import pickle

# ── Load ──────────────────────────────────────────────────────────────────────
df = pd.read_csv("kolkata_crowd_data.csv")
print(f"Loaded {len(df)} rows")
print(f"Label distribution:\n{df['label'].value_counts()}\n")

# ── Encode ────────────────────────────────────────────────────────────────────
le_weather = LabelEncoder()
le_line    = LabelEncoder()
le_station = LabelEncoder()
le_train   = LabelEncoder()   # NEW — train_number
le_label   = LabelEncoder()


df["line_enc"]    = le_line.fit_transform(df["line"])
df["station_enc"] = le_station.fit_transform(df["station"])
df["train_enc"]   = le_train.fit_transform(df["train_number"].astype(str))
df["label_enc"]   = le_label.fit_transform(df["label"])
df["is_peak"]     = df["hour_of_day"].apply(lambda h: 1 if (6<=h<=10 or 16<=h<=20) else 0)

print(f"Label classes:  {list(le_label.classes_)}")
print(f"Lines:          {list(le_line.classes_)}")
print(f"Unique trains:  {df['train_number'].nunique()}")
print(f"Unique stations:{df['station'].nunique()}\n")

FEATURES = [
    "hour_of_day",
    "day_of_week",
    "train_enc",
    "station_enc",
    "line_enc",
    "month",
    "weather_enc",
    "is_holiday",
    "is_peak",
]

X = df[FEATURES]
y = df["label_enc"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# ── Train ─────────────────────────────────────────────────────────────────────
print("Training Random Forest...")
model = RandomForestClassifier(
    n_estimators=200,
    max_depth=18,
    min_samples_leaf=3,
    random_state=42,
    class_weight="balanced",
    n_jobs=1,
)
model.fit(X_train, y_train)

# ── Evaluate ──────────────────────────────────────────────────────────────────
y_pred = model.predict(X_test)
acc    = accuracy_score(y_test, y_pred)

print("=" * 50)
print(f"  ACCURACY: {acc*100:.2f}%")
print("=" * 50)

print("\nClassification Report:")
print(classification_report(y_test, y_pred, target_names=le_label.classes_))

print("Confusion Matrix:")
classes = le_label.classes_
print(f"{'':12}", end="")
for c in classes: print(f"{c:12}", end="")
print()
cm = confusion_matrix(y_test, y_pred)
for i, row in enumerate(cm):
    print(f"{classes[i]:12}", end="")
    for val in row: print(f"{val:<12}", end="")
    print()

print("\nFeature Importance:")
for feat, imp in sorted(
    zip(FEATURES, model.feature_importances_),
    key=lambda x: -x[1]
):
    bar = "█" * int(imp * 80)
    print(f"  {feat:20s} → {imp:.3f}  {bar}")

# Cross-validation skipped to save RAM

# ── Save ──────────────────────────────────────────────────────────────────────
with open("crowd_model.pkl", "wb") as f:
    pickle.dump({
        "model":      model,
        "le_weather": le_weather,
        "le_line":    le_line,
        "le_station": le_station,
        "le_train":   le_train,   # NEW — needed in main.py predict
        "le_label":   le_label,
        "features":   FEATURES,
    }, f)

print("\n✅ Model saved → crowd_model.pkl")
print(f"   Labels: {list(le_label.classes_)}")
print(f"   Trains: {len(le_train.classes_)} encoded")
print("   AVOID=RED  CAUTION=YELLOW  SAFE=GREEN  (mapped in main.py)")