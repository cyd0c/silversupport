import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import accuracy_score, classification_report
from imblearn.combine import SMOTETomek
import joblib

# --- Load Stroke Data ---
healthcare_df = pd.read_csv("healthcare.csv")

# Fill missing BMI values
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

# Define features and target
X = healthcare_df.drop(
    columns=["id", "stroke", "hypertension", "heart_disease"]
)  # Removing weak features
y = healthcare_df["stroke"]

# Split data into training and testing sets
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Apply SMOTETomek for better balancing
smote_tomek = SMOTETomek(random_state=42)
X_train_resampled, y_train_resampled = smote_tomek.fit_resample(X_train, y_train)

# Train Gradient Boosting Classifier
stroke_model = GradientBoostingClassifier(
    n_estimators=500, learning_rate=0.05, max_depth=5, random_state=42
)
stroke_model.fit(X_train_resampled, y_train_resampled)

# Evaluate model
y_pred = stroke_model.predict(X_test)
print(" Stroke Prediction Model Accuracy:", accuracy_score(y_test, y_pred))
print(classification_report(y_test, y_pred))

# Save Model and Scaler as stroke_model2.pkl and scaler2.pkl
joblib.dump(stroke_model, "stroke_model2.pkl")
joblib.dump(scaler, "scaler2.pkl")

print(" Stroke Model Retrained and Saved as stroke_model2.pkl!")
