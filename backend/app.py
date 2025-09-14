from flask import Flask, jsonify, request
from flask_cors import CORS
import json
import random
from datetime import datetime
import time
import threading
from ai.predictor import get_ml_predictions, train_and_save_model

# Assuming these imports exist in your project
# from ai.predictor import generate_suggestion
# import smtplib
# from email.message import EmailMessage

app = Flask(__name__)
CORS(app)

# --- Load Simulated Data ---
try:
    with open('data/simulated_data.json') as f:
        simulated_data_source = json.load(f)
except FileNotFoundError:
    simulated_data_source = [
        {"generation": 3.4, "usage": 14.8, "battery": 78, "co2_saved": 12.4, "weather": "sunny", "trees_saved": 3},
        {"generation": 4.1, "usage": 15.1, "battery": 82, "co2_saved": 13.5, "weather": "sunny", "trees_saved": 4},
        {"generation": 2.2, "usage": 16.5, "battery": 65, "co2_saved": 9.2, "weather": "cloudy", "trees_saved": 2},
    ]

# --- Global state variables ---
current_data_index = 0
current_weather = 'sunny'
outage_active = False
# This will be the master copy of our current simulated data
current_data = simulated_data_source[0].copy()

# Trading state variables
trading_state = {
    "sold": 0,
    "bought": 0,
    "credits": 100.0,
    "price": 2.0,  # Price per kWh in $
    "wallet": {
        "available": 50.0,
        "reserved": 0.0,
        "total": 50.0
    }
}
# Trading history list
trading_history = []

# Emergency log list
emergency_log = [
    {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "type": "info",
        "title": "System Initialized",
        "message": "All systems online and ready. Status: Normal."
    }
]

# Settings state for the new options
system_settings = {
    "trading_enabled": True,
    "ml_model_type": "basic",
    "preferences": {
        "language": "English",
        "theme": "Dark (Default)",
        "units": "Metric (kW, kWh)",
    },
    "system_config": {
        "battery_mode": "Automatic (Recommended)",
        "export_limit": 50,
        "storm_mode": False,
        "remote_access": True,
    },
    "alerts": {
        "email": True,
        "push": True,
        "sms": False
    },
    "alert_types": {
        "system": True,
        "maintenance": True,
        "weather": True
    }
}

# Simulated user data for the map
solar_users = [
    { "id": "User A", "lat": 17.42, "lon": 78.48 },
    { "id": "User B", "lat": 17.39, "lon": 78.49 },
    { "id": "User C", "lat": 17.38, "lon": 78.44 }
]

def update_current_data():
    """
    Updates the master current_data object based on simulation state.
    This function is called by the background thread to ensure data consistency.
    """
    global current_data_index, current_data, current_weather, outage_active, simulated_data_source
    
    # Get the original data point from the simulated data array
    data = simulated_data_source[current_data_index].copy()

    if outage_active:
        data['generation'] = 0.0
        data['usage'] = random.uniform(5.0, 10.0)
        data['battery'] = max(0, data['battery'] - random.uniform(1, 3))
        data['co2_saved'] = 0.0
    else:
        if current_weather == 'cloudy':
            data['generation'] = round(random.uniform(1.0, 2.5), 1)
        elif current_weather == 'rainy':
            data['generation'] = round(random.uniform(0.1, 0.5), 1)
        else:
            data['generation'] = round(random.uniform(3.0, 5.0), 1)
    
    data['weather'] = current_weather
    current_data = data
    current_data_index = (current_data_index + 1) % len(simulated_data_source)


def generate_analytics_data():
    """Generates dynamic data for the analytics page charts, now with ML-driven predictions."""
    predictions = get_ml_predictions(current_weather)

    if system_settings["ml_model_type"] == "advanced":
        predicted_data = [p + random.uniform(-0.5, 0.5) for p in predictions['generation']]
        actual_data = [p + random.uniform(-0.1, 0.1) for p in predicted_data]
    else: # basic model
        predicted_data = predictions['generation']
        actual_data = [p + random.uniform(-1, 1) for p in predicted_data]


    return {
        "predicted_vs_actual": {
            "labels": predictions['labels'],
            "predicted": [round(x, 1) for x in predicted_data],
            "actual": [round(x, 1) for x in actual_data]
        },
        "peak_hours": [round(random.uniform(1.0, 1.5), 1), round(random.uniform(2.5, 3.0), 1), round(random.uniform(3.5, 4.0), 1), round(random.uniform(2.0, 2.5), 1), round(random.uniform(0.5, 1.0), 1)],
        "distribution": {
            "home": random.randint(35, 45),
            "battery": random.randint(30, 40),
            "grid": random.randint(20, 30)
        },
        "forecast": [round(random.uniform(12.0, 13.0), 1), round(random.uniform(15.0, 16.0), 1), round(random.uniform(13.0, 14.0), 1), round(random.uniform(12.5, 13.5), 1), round(random.uniform(14.5, 15.5), 1), round(random.uniform(16.0, 17.0), 1), round(random.uniform(17.0, 18.0), 1)],
        "confidence": [round(random.uniform(1.8, 2.2), 1), round(random.uniform(2.3, 2.7), 1), round(random.uniform(1.6, 2.0), 1), round(random.uniform(1.8, 2.2), 1), round(random.uniform(2.0, 2.4), 1), round(random.uniform(1.7, 2.1), 1), round(random.uniform(1.8, 2.2), 1)],
        "ai_info": {
            "accuracy": f"{random.uniform(93.0, 96.0):.1f}%",
            "data_points": random.randint(12000, 13000),
            "last_trained": "2 days ago",
            "next_update": "Tomorrow"
        },
        "trading_stats": {
            "sold": trading_state["sold"],
            "bought": trading_state["bought"],
            "credits": trading_state["credits"]
        }
    }

# --- Dashboard & AI APIs ---
@app.route('/api/solar-data', methods=['GET'])
def solar_data():
    """Returns the master current_data object for a live data stream."""
    return jsonify(current_data)

@app.route('/api/suggestions', methods=['GET'])
def suggestions():
    """Returns a suggestion based on the current simulated data."""
    suggestion = {"message": "Dummy suggestion based on ML model output."}
    return jsonify({
        "data": current_data,
        "suggestion": suggestion
    })

# --- Advanced Voice Assistant API ---
@app.route('/api/voice-query', methods=['POST'])
def voice_query():
    """
    Receives a text query from the voice assistant and returns a relevant response.
    """
    data = request.get_json()
    query = data.get('query', '').lower()
    
    response = "I'm sorry, I didn't understand that."
    
    if "battery" in query:
        response = f"The battery level is currently at {current_data['battery']} percent."
    elif "generation" in query:
        response = f"Current power generation is {current_data['generation']} kilowatts."
    elif "weather" in query:
        response = f"The current weather is {current_data['weather']}."
    elif "consumed" in query or "usage" in query:
        response = f"Today, you have consumed {current_data['usage']} kilowatt hours."
    elif "co2" in query or "carbon" in query or "saved" in query:
        response = f"You have saved {current_data['co2_saved']} kilograms of CO₂ today, which is equivalent to planting {current_data.get('trees_saved', 3)} trees."
    elif "hello" in query or "hi" in query:
        response = "Hello! How can I help you with your solar system today?"
    
    return jsonify({"response": response})

# --- Prediction Graph API ---
@app.route('/api/predict', methods=['GET'])
def predict_data():
    """Returns predictions from the trained ML model for the next 24 hours."""
    return jsonify(get_ml_predictions(current_weather))

# --- Helper function for dynamic emergency log messages ---
def generate_log_message():
    global solar_users
    outage_user = random.choice(solar_users)
    supplier_user = random.choice([u for u in solar_users if u['id'] != outage_user['id']])
    energy_transferred = round(random.uniform(1.0, 5.0), 1)
    
    log_entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "type": "outage",
        "title": "Grid Outage Detected",
        "message": f"Grid power failure detected at {outage_user['id']}. System switched to solar backup."
    }
    share_log_entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "type": "info",
        "title": "Energy Sharing Initiated",
        "message": f"Auto-supplied {energy_transferred} kWh to {outage_user['id']} from {supplier_user['id']}'s surplus.",
        "outage_user": outage_user,
        "supplier_user": supplier_user,
        "amount": energy_transferred
    }
    return [log_entry, share_log_entry]


# --- Simulation Controls API ---
@app.route('/api/simulate', methods=['POST'])
def simulate():
    """Updates the backend state to simulate a weather change or grid outage."""
    global current_weather, outage_active, emergency_log
    data = request.get_json()
    scenario = data.get('scenario')
    message = ""

    if scenario == 'weather':
        weather = data.get('weather')
        if weather in ['sunny', 'cloudy', 'rainy']:
            current_weather = weather
            outage_active = False
            message = f"Weather simulated to '{current_weather}'."
        else:
            message = "Invalid weather scenario."
    elif scenario == 'outage':
        outage_active = True
        message = "Grid outage has been simulated."
        new_log_entries = generate_log_message()
        emergency_log.insert(0, new_log_entries[0])
        emergency_log.insert(0, new_log_entries[1])
    elif scenario == 'restore':
        outage_active = False
        message = "Grid connection restored."
    else:
        message = "Invalid simulation scenario."
        return jsonify({"message": message}), 400

    update_current_data() # Update the data immediately after a simulation
    return jsonify({
        "message": message,
        "generation": current_data['generation'],
        "usage": current_data['usage'],
        "battery": current_data['battery'],
        "co2_saved": current_data['co2_saved'],
        "weather": current_data['weather']
    })

# --- Automatic Energy Management Functionality (Daemon Thread) ---
def auto_manage_energy():
    """
    A background thread to automatically manage energy trading and data updates.
    This daemon thread ensures data consistency across all API calls.
    """
    global trading_state, emergency_log, system_settings, current_data
    while True:
        # First, update the master data object
        update_current_data()
        
        # Then, perform automatic trades based on the new data
        if system_settings.get('trading_enabled', False):
            current_battery = current_data.get('battery')
            
            if current_battery < 10 and trading_state['credits'] > 0:
                amount_to_buy = random.uniform(1.0, 3.0)
                price_to_pay = round(amount_to_buy * trading_state['price'], 2)
                if trading_state['credits'] >= price_to_pay:
                    trading_state['bought'] = round(trading_state['bought'] + amount_to_buy, 2)
                    trading_state['credits'] = round(trading_state['credits'] - price_to_pay, 2)
                    trading_state['wallet']['available'] = round(trading_state['wallet']['available'] + amount_to_buy, 2)
                    trading_state['wallet']['total'] = round(trading_state['wallet']['total'] + amount_to_buy, 2)
                    
                    log_entry = {
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "type": "trade",
                        "title": "Automatic Energy Trade",
                        "message": f"Low battery detected. System automatically bought {round(amount_to_buy, 1)} kWh."
                    }
                    emergency_log.insert(0, log_entry)
            
            elif current_battery > 90 and trading_state['wallet']['available'] > 0:
                amount_to_sell = random.uniform(1.0, 3.0)
                price_to_earn = round(amount_to_sell * trading_state['price'], 2)
                if trading_state['wallet']['available'] >= amount_to_sell:
                    trading_state['sold'] = round(trading_state['sold'] + amount_to_sell, 2)
                    trading_state['credits'] = round(trading_state['credits'] + price_to_earn, 2)
                    trading_state['wallet']['available'] = round(trading_state['wallet']['available'] - amount_to_sell, 2)
                    trading_state['wallet']['total'] = round(trading_state['wallet']['total'] - amount_to_sell, 2)
                    
                    log_entry = {
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "type": "trade",
                        "title": "Automatic Energy Trade",
                        "message": f"Battery surplus detected. System automatically sold {round(amount_to_sell, 1)} kWh."
                    }
                    emergency_log.insert(0, log_entry)
        
        # Sleep for 5 seconds (the original dashboard update interval)
        time.sleep(5)


# --- Trading APIs ---
@app.route('/api/trading-status', methods=['GET'])
def trading_status():
    """Returns the current trading summary."""
    return jsonify(trading_state)

@app.route('/api/trade', methods=['POST'])
def trade():
    """Handles buying and selling energy."""
    global trading_state, trading_history
    data = request.get_json()
    action = data.get('action')
    amount = float(data.get('amount'))

    if not system_settings.get("trading_enabled"):
        return jsonify({"status": "failed", "message": "Trading system is currently disabled in settings."}), 400

    if action not in ["sell", "buy"] or amount <= 0:
        return jsonify({"status": "failed", "message": "Invalid trade request."}), 400

    credits_change = round(amount * trading_state['price'], 2)
    message = ""

    if action == "sell":
        if trading_state['wallet']['available'] >= amount:
            trading_state['sold'] = round(trading_state['sold'] + amount, 2)
            trading_state['credits'] = round(trading_state['credits'] + credits_change, 2)
            trading_state['wallet']['available'] = round(trading_state['wallet']['available'] - amount, 2)
            trading_state['wallet']['total'] = round(trading_state['wallet']['total'] - amount, 2)
            message = f"Successfully sold {amount} kWh for {credits_change} $."
        else:
            return jsonify({"status": "failed", "message": "Insufficient energy to sell."}), 400
    
    elif action == "buy":
        if trading_state['credits'] >= credits_change:
            trading_state['bought'] = round(trading_state['bought'] + amount, 2)
            trading_state['credits'] = round(trading_state['credits'] - credits_change, 2)
            trading_state['wallet']['available'] = round(trading_state['wallet']['available'] + amount, 2)
            trading_state['wallet']['total'] = round(trading_state['wallet']['total'] + amount, 2)
            message = f"Successfully bought {amount} kWh for {credits_change} $."
        else:
            return jsonify({"status": "failed", "message": "Insufficient credits to buy."}), 400
            
    trading_history.insert(0, {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "action": action,
        "amount": amount,
        "credits": credits_change if action == "sell" else -credits_change
    })
    if len(trading_history) > 20:
        trading_history.pop()

    return jsonify({"status": "success", "message": message, "credits": trading_state['credits']})

@app.route('/api/trading-history', methods=['GET'])
def trading_history_api():
    """Returns the list of recent trades."""
    return jsonify(trading_history)

# --- Emergency Page APIs ---
@app.route('/api/emergency', methods=['GET'])
def emergency():
    return jsonify({
        "status": "Emergency Triggered",
        "type": "Battery Overload",
        "level": "High"
    })

@app.route('/api/emergency-log', methods=['GET'])
def get_emergency_log():
    global emergency_log
    return jsonify(emergency_log)

# --- Analytics Page API ---
@app.route('/api/analytics', methods=['GET'])
def analytics():
    """Returns dynamic data for the analytics page charts."""
    return jsonify(generate_analytics_data())

# --- Maintenance Page APIs ---
@app.route('/api/maintenance', methods=['GET'])
def get_maintenance_data():
    return jsonify({
        "chart": {
            "labels": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul"],
            "efficiency": [88, 85, 82, 90, 93, 89, 86],
            "cleaning_dates": [None, 90, None, None, 93, None, 86]
        }
    })

@app.route('/api/maintenance-history', methods=['GET'])
def maintenance_history():
    return jsonify([
        {"date": "2023-05-15", "task": "Panel Cleaning", "type": "Routine", "status": "Completed", "technician": "SolarCare Pro"},
        {"date": "2023-04-02", "task": "System Inspection", "type": "Quarterly", "status": "Completed", "technician": "SolarCare Pro"},
        {"date": "2023-03-10", "task": "Firmware Update", "type": "Software", "status": "Completed", "technician": "Remote"},
        {"date": "2023-02-28", "task": "Inverter Maintenance", "type": "Preventive", "status": "Completed", "technician": "SolarCare Pro"}
    ])

@app.route('/api/schedule-task', methods=['POST'])
def schedule_task():
    return jsonify({"message": "Task has been scheduled successfully!"})

@app.route('/api/task-info', methods=['POST'])
def task_info():
    return jsonify({"message": "Detailed task information retrieved."})

@app.route('/api/update-firmware', methods=['POST'])
def update_firmware():
    return jsonify({"message": "Firmware update completed."})

@app.route('/api/release-notes', methods=['GET'])
def release_notes():
    return jsonify({
        "notes": "Version 2.3.5: Improved performance, enhanced grid synchronization, and reduced latency in monitoring."
    })

# --- SETTINGS PAGE API ---
@app.route('/api/settings/get', methods=['GET'])
def get_settings():
    global system_settings
    response_data = system_settings.copy()
    response_data['system_operations'] = {
        'trading_enabled': response_data.pop('trading_enabled'),
        'ml_model_type': response_data.pop('ml_model_type')
    }
    return jsonify(response_data)

@app.route('/api/settings/preferences', methods=['POST'])
def save_preferences():
    global system_settings
    data = request.get_json()
    system_settings["preferences"].update(data)
    return jsonify({"message": "Preferences saved successfully!"})

@app.route('/api/settings/reset', methods=['POST'])
def reset_preferences():
    return jsonify({"message": "Preferences reset to default"})

@app.route('/api/settings/config', methods=['POST'])
def system_config():
    global system_settings
    data = request.get_json()
    system_settings["system_config"].update(data)
    return jsonify({"message": "System configuration updated"})

@app.route('/api/settings/operations', methods=['POST'])
def system_operations():
    global system_settings
    data = request.get_json()
    system_settings["trading_enabled"] = data.get("trading_enabled", system_settings["trading_enabled"])
    system_settings["ml_model_type"] = data.get("ml_model_type", system_settings["ml_model_type"])
    return jsonify({"message": "System operations settings updated."})

@app.route('/api/settings/security', methods=['POST'])
def update_password():
    data = request.get_json()
    if data.get("new_password") == data.get("confirm_password"):
        return jsonify({"message": "Password updated"})
    else:
        return jsonify({"message": "Passwords do not match"}), 400

@app.route('/api/settings/2fa', methods=['POST'])
def setup_2fa():
    data = request.get_json()
    number = data.get("mobile")
    return jsonify({"message": f"OTP sent to {number}", "otp": "123456"})

@app.route('/api/settings/alerts', methods=['POST'])
def alert_settings():
    global system_settings
    data = request.get_json()
    system_settings["alerts"].update(data)
    return jsonify({"message": "Alert preference updated"})

# --- Start Server ---
if __name__ == '__main__':
    # On startup, train the model once.
    train_and_save_model()
    # Start the automatic energy management in a separate thread
    data_updater_thread = threading.Thread(target=auto_manage_energy)
    data_updater_thread.daemon = True # Daemonize thread to exit with main app
    data_updater_thread.start()
    app.run(debug=True)
