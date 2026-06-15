# ─────────────────────────────────────────────────────────────────────────────
# MAICRAS-India  |  utils/evaluate_ml.py
#
# Model Evaluation Script: Confusion Matrix & Accuracy Metrics
# ─────────────────────────────────────────────────────────────────────────────

import pandas as pd
import numpy as np
import sqlite3
import os
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import confusion_matrix, classification_report, accuracy_score
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from config.cities import get_aqi_category

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge_base", "knowledge_base.db")
OUTPUT_IMAGE = os.path.join(os.path.dirname(__file__), "..", "ml_performance.png")

def evaluate_model():
    if not os.path.exists(DB_PATH):
        print("Error: Knowledge Base DB not found.")
        return

    conn = sqlite3.connect(DB_PATH)
    # Fetch historical data with all pollutants
    df_raw = pd.read_sql_query("SELECT city, last_update, pollutant_id, avg_value FROM air_history", conn)
    conn.close()

    if df_raw.empty:
        print("Error: No data in air_history table.")
        return

    # Pivot to get pollutants as columns
    df_pivoted = df_raw.pivot_table(index=['city', 'last_update'], 
                                   columns='pollutant_id', 
                                   values='avg_value', 
                                   aggfunc='mean').reset_index().dropna(subset=['composite_aqi'])
    
    # Feature Engineering
    df_pivoted['dt'] = pd.to_datetime(df_pivoted['last_update'])
    df_pivoted['month'] = df_pivoted['dt'].dt.month
    df_pivoted['is_winter'] = df_pivoted['month'].apply(lambda x: 1 if x in [10, 11, 12, 1] else 0)
    
    def aqi_to_label(aqi):
        if aqi <= 100: return "Good"
        if aqi <= 200: return "Moderate"
        if aqi <= 300: return "Poor"
        if aqi <= 400: return "Unhealthy"
        if aqi <= 500: return "Severe"
        return "Hazardous"

    df_pivoted['label'] = df_pivoted['composite_aqi'].apply(aqi_to_label)
    
    # Feature Selection
    X = df_pivoted[['month', 'is_winter']]
    X = pd.concat([X, pd.get_dummies(df_pivoted['city'])], axis=1)
    
    for p in ['pm25', 'pm10', 'no2', 'so2']:
        if p in df_pivoted.columns:
            X[p] = df_pivoted[p].fillna(df_pivoted[p].mean())

    y = df_pivoted['label']

    # Train/Test Split
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    clf = RandomForestClassifier(n_estimators=100, random_state=42)
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)

    # Metrics
    acc = accuracy_score(y_test, y_pred)
    labels = ["Good", "Moderate", "Poor", "Unhealthy", "Severe", "Hazardous"]
    # Filter labels present in test set
    labels = [l for l in labels if l in y_test.unique() or l in y_pred]
    cm = confusion_matrix(y_test, y_pred, labels=labels)

    # Plotting
    plt.figure(figsize=(10, 8))
    sns.heatmap(cm, annot=True, fmt='g', cmap='Blues', xticklabels=labels, yticklabels=labels)
    plt.title(f'Climate Risk Classification (Upgraded Features)\n(Accuracy: {acc:.2%})')
    plt.xlabel('Predicted Label')
    plt.ylabel('Actual Label')
    plt.tight_layout()
    plt.savefig(OUTPUT_IMAGE)
    
    print(f"Upgraded Evaluation Complete. Accuracy: {acc:.2%}")
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))
    return OUTPUT_IMAGE

if __name__ == "__main__":
    evaluate_model()
