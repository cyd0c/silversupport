import joblib
import numpy as np
import pandas as pd


stroke_model = joblib.load("stroke_model2.pkl")
scaler = joblib.load("scaler2.pkl")


test_input = pd.DataFrame(
    [[1, 23, 1, 2, 0, 200.0, 30.5, 1]],
    columns=[
        "gender",
        "age",
        "ever_married",
        "work_type",
        "Residence_type",
        "avg_glucose_level",
        "bmi",
        "smoking_status",
    ],
)


test_input[["age", "avg_glucose_level", "bmi"]] = scaler.transform(
    test_input[["age", "avg_glucose_level", "bmi"]]
)


prob = stroke_model.predict_proba(test_input)[0][1]
threshold = 0.25
prediction = "Risk Detected" if prob > threshold else "No Risk"

print(f" Prediction Result: {prediction} (Probability: {prob:.4f})")
