import pandas as pd
from sklearn.linear_model import LinearRegression
import joblib
import random

def train_and_save_model():
    """
    Trains a simple Linear Regression model on simulated data and saves it.
    This function should be run once to generate the model files.
    """
    # Create a dummy dataset from scratch or load from CSV
    data = {
        'time_of_day': list(range(24)),
        # 0=Sunny, 1=Cloudy, 2=Rainy
        'weather_score': [0, 0, 0, 1, 1, 2, 2, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        'future_generation_kW': [0.1, 0.2, 0.5, 1.2, 2.5, 3.8, 4.5, 4.2, 3.5, 2.8, 2.0, 1.5, 0.8, 0.4, 0.2, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
        'future_demand_kW': [1.5, 1.4, 1.3, 1.2, 1.2, 1.5, 2.0, 2.5, 2.8, 3.0, 3.2, 3.1, 2.9, 2.5, 2.2, 2.0, 1.8, 1.6, 1.5, 1.4, 1.3, 1.2, 1.1, 1.0]
    }
    df = pd.DataFrame(data)

    # Features (X) and Target (y)
    X = df[['time_of_day', 'weather_score']]
    y_gen = df['future_generation_kW']
    y_dem = df['future_demand_kW']

    # Train models
    model_gen = LinearRegression()
    model_gen.fit(X, y_gen)
    model_dem = LinearRegression()
    model_dem.fit(X, y_dem)
    
    # Save the trained models to be used later
    joblib.dump(model_gen, 'generation_model.pkl')
    joblib.dump(model_dem, 'demand_model.pkl')
    print("Models trained and saved successfully.")

def get_ml_predictions(current_weather_str):
    """
    Loads the pre-trained models and makes a 24-hour prediction based on weather.
    """
    try:
        model_gen = joblib.load('generation_model.pkl')
        model_dem = joblib.load('demand_model.pkl')
    except FileNotFoundError:
        # If models don't exist, train them first.
        train_and_save_model()
        model_gen = joblib.load('generation_model.pkl')
        model_dem = joblib.load('demand_model.pkl')

    # Convert weather string to a numerical score
    weather_mapping = {'sunny': 0, 'cloudy': 1, 'rainy': 2}
    weather_score = weather_mapping.get(current_weather_str, 0)
    
    # Create input features for the model for the next 24 hours
    prediction_hours = pd.DataFrame({
        'time_of_day': list(range(24)),
        'weather_score': [weather_score] * 24
    })
    
    # Make predictions
    generation_pred = model_gen.predict(prediction_hours)
    demand_pred = model_dem.predict(prediction_hours)
    
    return {
        "labels": [f"{i}:00" for i in range(24)],
        "generation": [round(max(0, x), 1) for x in generation_pred],
        "demand": [round(max(0, x), 1) for x in demand_pred]
    }
