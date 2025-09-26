from flask import Flask, render_template_string

app = Flask(__name__)

@app.route("/")
def home():
    return render_template_string("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>My Web Page</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 40px; }
                h1 { color: #2c3e50; }
                p { color: #34495e; }
            </style>
        </head>
        <body>
            <h1>Welcome to My Web Page!</h1>
            <p>This page is powered by Python & Flask 🚀</p>
        </body>
        </html>
    """)

if __name__ == "__main__":
    app.run(debug=True)
