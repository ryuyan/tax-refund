import logging
from flask import Flask, request, make_response, jsonify,render_template,session,redirect, url_for, flash
from logger import get_simple_console_logger
from flask_cors import CORS
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import joblib
from datetime import datetime, timedelta
import requests
from const import PREDICT_URL, IRS_URL, DEFAULT_PROCESSING_TIME,REFRESH_INTERVAL
import asyncio
import threading
import time
from db.extensions import db
from db.user import User   # safe now, no circular import
from db.tax_return import TaxReturn
from db.tax_return_status import TaxReturnStatus
from zoneinfo import ZoneInfo



logging.basicConfig(level=logging.DEBUG)
logger = get_simple_console_logger(__name__, logging.INFO)

app = Flask(__name__)
app.secret_key = "supersecretkey"  # required for sessions & flash messages
CORS(app)

app.config["SQLALCHEMY_DATABASE_URI"] = "postgresql://admin:admin@localhost:5432/mydb"
#db = SQLAlchemy(app)
db.init_app(app)

with app.app_context():
    db.create_all()
    
@app.route("/")
def home():
    return render_template("index.html")

@app.template_filter("localtime")
def localtime_filter(dt):
    return dt.astimezone(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d %H:%M:%S")
    
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session["user"] = user.username
            session["user_id"] = user.user_id
            flash("Login successful!", "success")
            return redirect(url_for("home"))
        else:
            flash("Invalid username or password", "danger")

    
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))

@app.route("/refund")
def refund():
    user_id = session["user_id"]  
    tax_year = datetime.now().year - 1
    refund_data = []
    tax_return = TaxReturn.query.get((user_id, tax_year))

    # Display empty page is tax return is not filed
    if not tax_return:
        return render_template("refund.html", refund_data=refund_data)
        
    refund_records = get_refund(user_id, tax_year)
    now = datetime.now()

    if refund_records is not None:
        for record in refund_records:
            data = {}
            data["user_id"]=record.user_id
            data["tax_year"]=record.tax_year
            data["filed_at"]=record.filed_at.strftime("%-m/%-d/%Y, %-I:%M:%S %p")
            data["state"]=record.state
            data["refund_status"]=record.refund_status
            data["processing_time"]=record.processing_time
            #print(f"The refund status was updated {now - record.last_modified_at} seconds ago, refresh_interval: {timedelta(seconds=REFRESH_INTERVAL)}")
            
            #if record.refund_status != 3 and record.last_modified_at is not None and (now - record.last_modified_at) > timedelta(seconds=REFRESH_INTERVAL):
                #(irs_status, completion_time) = get_refund_status(user_id, tax_year, record.state)
                #if irs_status != -1:
                #    record.refund_status = irs_status
                #    record.completed_at = completion_time
                #asyncio.create_task(get_refund_status_from_irs(user_id, tax_year, record.state))
            #    thread = threading.Thread(
            #        target=async_get_refund_status, 
            #        args=(user_id, tax_year, record.state)  # 👈 pass parameters here
            #    )
            #    thread.start()
            if record.processing_time is None or record.processing_time == 0:            
                data["processing_time"] = get_estimated_processing_time(tax_return, record.state)
            completion_date = record.filed_at + timedelta(days=data["processing_time"])
            data["estimated_completion_date"] = completion_date.strftime("%-m/%-d/%Y")
            refund_data.append(data)
            
    return render_template("refund.html", refund_data=refund_data)
    
@app.route("/ajax_refund_status", methods=["GET"])
def ajax_refund_status():
    user_id = session["user_id"]  
    tax_year = datetime.now().year - 1
    state = request.args.get("state")
    cached_refund_status = TaxReturnStatus.query.get((user_id, tax_year,state))
    now = datetime.now()
    result = {}
    if cached_refund_status is not None and cached_refund_status.refund_status != 3 and cached_refund_status.last_modified_at is not None and (now - cached_refund_status.last_modified_at) > timedelta(seconds=REFRESH_INTERVAL):
        data = get_refund_status_from_irs(user_id, tax_year, state)
        result["refund_status"] = data["refund_status"]
        result["last_modified_at"] = data["updated_time"]
    else:
        result["refund_status"] = cached_refund_status.refund_status
        result["last_modified_at"] = cached_refund_status.last_modified_at.isoformat()
    return jsonify(result)
    
def get_refund(user_id: str, tax_year: int) -> list[TaxReturn]:
    # Check if record already exists
    refund_records = TaxReturnStatus.query.filter(
                        TaxReturnStatus.tax_year == tax_year,
                        TaxReturnStatus.user_id == user_id
                    ).all()
    if refund_records:
        return refund_records
    return None

def get_estimated_processing_time(refund_record: dict, state: str) -> int:
    payload = {
        "tax_year": refund_record.tax_year,
        "state":state,
        "is_amended": 0,
        "is_eitc": refund_record.is_eitc,
        "is_actc": refund_record.is_actc,
        "is_direct_deposit": refund_record.is_direct_deposit,
        "is_paper_check": refund_record.is_paper_check,
        "filing_year":2025,
        "filing_month": 3,
        "filing_week": 1,
        "filing_dayofweek": 1
    }
    try:
        # Send POST request
        print(f"Calling prediction model to get estimated processing time")
        response = requests.post(PREDICT_URL, json=payload, verify=False)
        print(response)
        status = response.status_code
        if status != 200:
            return DEFAULT_PROCESSING_TIME
        data = response.json()
        processing_time = int(data["predicted_processing_time_days"])
        #TaxReturnStatus.query.get(
        #    TaxReturnStatus.user_id == refund_record.user_id,
        #    TaxReturnStatus.tax_year == refund_record.tax_year,
        #    TaxReturnStatus.state == state,
        #).update({
        #    TaxReturnStatus.processing_time: processing_time
        #})
        #db.session.commit()
        return int(data["predicted_processing_time_days"])
    except Exception as e:
        print(e)
        return DEFAULT_PROCESSING_TIME

def get_refund_status_from_irs(user_id: int, tax_year: int, state: str):
    payload = {
        "user_id": user_id,
        "tax_year": tax_year,
        "state": state
    }
    try:
        # Send POST request
        print("async call to get refund status")      
        time.sleep(5)  # simulate async work
        response = requests.post(IRS_URL, json=payload, verify=False)
        status = response.status_code
        if status == 200:
            data = response.json()
            print(f"Refund status for {user_id},{tax_year},{state}: {data}")
            if data["refund_status"] != -1:
                from http_app import app, db
                with app.app_context():
                    TaxReturnStatus.query.filter(
                        TaxReturnStatus.user_id == user_id,
                        TaxReturnStatus.tax_year == tax_year,
                        TaxReturnStatus.state == state,
                    ).update({
                        TaxReturnStatus.refund_status: data["refund_status"],
                        TaxReturnStatus.completed_at: data["updated_time"],
                        TaxReturnStatus.last_modified_at: datetime.now()
                    })
                    db.session.commit()
                    print("Refund status was updated for {user_id},{tax_year},{state}")
                #return (data["refund_status"], data["updated_time"])
            print("async call to get refund status done")      
            return data
    except Exception as e:
        print("async call to get refund status failed")
        print(e)
        
    
def get_refund_status(user_id: int, tax_year: int, state: str):
    payload = {
        "user_id": user_id,
        "tax_year": tax_year,
        "state": state
    }
    try:
        # Send POST request
        response = requests.post(IRS_URL, json=payload, verify=False)
        status = response.status_code
        if status != 200:
            return (-1, None)
        data = response.json()
        return (data["refund_status"], data["updated_time"])
    except Exeption as e:
        return (-1, None)


@app.route("/mock-data", methods=["GET", "POST"])
def mock_data():
    if request.method == "POST":
        filing_time = request.form.get("filing_time")
        tax_year = int(request.form.get("tax_year"))
        user_id = session["user_id"]  # mock user id, replace with session user
        state = request.form.get("state")
        is_eitc=int(request.form.get("is_EITC")),
        is_actc=int(request.form.get("is_ACTC")),
        is_direct_deposit=int(request.form.get("is_direct_deposit")),
        is_paper_check=int(request.form.get("is_paper_check")),
        
        # Check if record already exists
        existing = TaxReturn.query.get((user_id, tax_year))
        if existing:
            flash("Record already exists for this user and tax year!", "danger")
            return redirect(url_for("mock_data"))

        new_records = []
        new_records.append(TaxReturn(
            user_id=user_id,
            tax_year=tax_year,
            is_eitc=is_eitc,
            is_actc=is_actc,
            is_direct_deposit=is_direct_deposit,
            is_paper_check=is_paper_check,
            filed_at=datetime.fromisoformat(request.form.get("filing_time")),
            refund_status=0
        ))

        new_records.append(
            TaxReturnStatus(
            user_id=user_id,
            tax_year=tax_year,
            return_type=1,
            state='FEDERAL',
            filed_at=datetime.fromisoformat(request.form.get("filing_time")),
            created_at=datetime.now(),
            last_modified_at=datetime.now(),    
            refund_status=0)
        )
        new_records.append(
            TaxReturnStatus(
            user_id=user_id,
            tax_year=tax_year,
            return_type=1,
            state=state,
            filed_at=datetime.fromisoformat(request.form.get("filing_time")),
            created_at=datetime.now(),
            last_modified_at=datetime.now(),    
            refund_status=0),
        )
        
        db.session.add_all(new_records)
        db.session.commit()

        return f"""
        <h2>Submitted Data</h2>
        <p>Filing Time: {filing_time}</p>
        <p>Tax Year: {tax_year}</p>
        <p>EITC: {is_eitc}</p>
        <p>ACTC: {is_actc}</p>
        <p>Direct Deposit: {is_direct_deposit}</p>
        <p>Paper Check: {is_paper_check}</p>
        <br><a href='/mock-data'>Go Back</a>
        """

    return render_template("mock_form.html")


    
    
if __name__ == '__main__':
    #from gevent.pywsgi import WSGIServer
    #http_server = WSGIServer(('0.0.0.0', 5000), app)
    #http_server.serve_forever()
    #app.run(host='0.0.0.0', port=5000)
    app.run(host='0.0.0.0', port=5000, ssl_context=('cert/cert.pem', 'cert/key.pem'))