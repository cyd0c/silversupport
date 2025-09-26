import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from imblearn.over_sampling import SMOTE
import joblib  # For saving models

# --- Load Datasets ---
cardio_df = pd.read_csv("cardio.csv", sep=";")
healthcare_df = pd.read_csv("healthcare.csv")

# --- Preprocess Cardiovascular Disease Data ---
X_cardio = cardio_df.drop(columns=["id", "cardio"])
y_cardio = cardio_df["cardio"]

# Split data into training and testing sets
X_train_cardio, X_test_cardio, y_train_cardio, y_test_cardio = train_test_split(
    X_cardio, y_cardio, test_size=0.2, random_state=42
)

# --- Preprocess Stroke Prediction Data ---
healthcare_df = healthcare_df.copy()
healthcare_df["bmi"] = healthcare_df["bmi"].fillna(healthcare_df["bmi"].median())

# Encode categorical variables
categorical_cols = [
    "gender",
    "ever_married",
    "work_type",
    "Residence_type",
    "smoking_status",
]
for col in categorical_cols:
    healthcare_df[col] = LabelEncoder().fit_transform(healthcare_df[col])

# Normalize numerical features
scaler = StandardScaler()
numerical_cols = ["age", "avg_glucose_level", "bmi"]
healthcare_df[numerical_cols] = scaler.fit_transform(healthcare_df[numerical_cols])

X_stroke = healthcare_df.drop(columns=["id", "stroke"])
y_stroke = healthcare_df["stroke"]

# Split data into training and testing sets
X_train_stroke, X_test_stroke, y_train_stroke, y_test_stroke = train_test_split(
    X_stroke, y_stroke, test_size=0.2, random_state=42
)

# --- Train Cardiovascular Disease Model (Random Forest) ---
cardio_model = RandomForestClassifier(
    n_estimators=100, random_state=42, class_weight="balanced"
)
cardio_model.fit(X_train_cardio, y_train_cardio)

# Evaluate
y_pred_cardio = cardio_model.predict(X_test_cardio)
print(
    "✅ Cardiovascular Disease Model Accuracy:",
    accuracy_score(y_test_cardio, y_pred_cardio),
)
print(classification_report(y_test_cardio, y_pred_cardio))

# --- Train Stroke Model (Random Forest with SMOTE) ---
smote = SMOTE(random_state=42)
X_train_stroke_resampled, y_train_stroke_resampled = smote.fit_resample(
    X_train_stroke, y_train_stroke
)

stroke_model = RandomForestClassifier(
    n_estimators=100, random_state=42, class_weight="balanced"
)
stroke_model.fit(X_train_stroke_resampled, y_train_stroke_resampled)

# Evaluate
y_pred_stroke = stroke_model.predict(X_test_stroke)
print(
    "✅ Stroke Prediction Model Accuracy:", accuracy_score(y_test_stroke, y_pred_stroke)
)
print(classification_report(y_test_stroke, y_pred_stroke))

# --- Save Models ---
joblib.dump(cardio_model, "cardio_rf_model.pkl")
joblib.dump(stroke_model, "stroke_rf_model.pkl")
joblib.dump(scaler, "scaler.pkl")

print("🎉 Models trained and saved successfully with Random Forest!")
