from flask import Flask, request, make_response, jsonify,render_template,session,redirect, url_for, flash
from flask_cors import CORS
import pandas as pd
import joblib
import requests

app = Flask(__name__)
CORS(app)

@app.route("/")
def home():
    return render_template("index.html")

# Load model once at startup
model = joblib.load("models/xgb_model.pkl")

@app.route("/predict", methods=["POST"])
def predict():
    data = request.get_json()
    df = pd.DataFrame([data])  # wrap into DataFrame
    prediction = model.predict(df)[0]
    print(f"prediction resuult: {prediction}")
    return jsonify({"predicted_processing_time_days": float(prediction)})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, ssl_context=('cert/cert.pem', 'cert/key.pem'))