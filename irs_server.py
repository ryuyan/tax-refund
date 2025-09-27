from flask import Flask, request, make_response, jsonify,render_template,session,redirect, url_for, flash
from flask_cors import CORS
import pandas as pd
import joblib
import requests
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app)

IRS_DATA = {}

@app.route("/irs_data", methods=["POST"])
def get_irs_data():
    data = request.get_json()
    (status, updated_time) = IRS_DATA.get((data["user_id"],data["tax_year"],data["state"]), (-1, ""))
    return jsonify({"refund_status": status, "updated_time": updated_time})
    
@app.route("/mock_irs_data", methods=["POST"])
def update_irs_data():
    data = request.get_json()
    IRS_DATA[(data["user_id"],data["tax_year"],data["state"])] = (data["refund_status"],datetime.now())
    return jsonify({"update": "SUCCESS"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002, ssl_context=('cert/cert.pem', 'cert/key.pem'))