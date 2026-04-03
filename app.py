from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from dotenv import load_dotenv
import os
import threading
from flask_cors import CORS

load_dotenv()

app = Flask(__name__)
CORS(app)
# Use SQLite for development, MySQL for production
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL') or 'sqlite:///portfolio.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Mail config
app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER')
app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT') or 587)
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
app.config['MAIL_USE_TLS'] = os.getenv('MAIL_USE_TLS', 'true').lower() in ('true', '1', 'yes')
app.config['MAIL_USE_SSL'] = os.getenv('MAIL_USE_SSL', 'false').lower() in ('true', '1', 'yes')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER') or app.config['MAIL_USERNAME']

db = SQLAlchemy(app)
mail = Mail(app)


class Contact(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    email = db.Column(db.String(256), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())


@app.route('/')
def index():
    return jsonify(status='ok')


# -------------------------------
# ASYNC EMAIL FUNCTION
# -------------------------------

def send_email_async(app, msg):
    with app.app_context():
        try:
            mail.send(msg)
            app.logger.info("Email sent successfully")
        except Exception as e:
            app.logger.error(f"Mail send failed: {e}")

# -------------------------------
# API ROUTE
# -------------------------------

@app.route('/api/contact', methods=['POST'])
def contact():
    try:
        data = request.get_json() or {}

        name = data.get('name')
        email = data.get('email')
        message = data.get('message')

        if not name or not email or not message:
            return jsonify(error='name, email and message are required'), 400

        # Save to DB
        new_contact = Contact(name=name, email=email, message=message)
        db.session.add(new_contact)
        db.session.commit()

        # Prepare Email
        msg = Message(
            subject=os.getenv('EMAIL_SUBJECT', f'New Contact: {name}'),
            sender=os.getenv('MAIL_USERNAME'),
            recipients=[os.getenv('TO_EMAIL')]
        )

        msg.html = f"""
        <h2>New Contact Message</h2>
        <p><b>Name:</b> {name}</p>
        <p><b>Email:</b> {email}</p>
        <p><b>Message:</b><br>{message}</p>
        """

        # Send email in background (IMPORTANT)
        threading.Thread(target=send_email_async, args=(app, msg)).start()

        return jsonify(success=True, message="Message sent successfully"), 200

    except Exception as e:
        app.logger.error(f"Error: {e}")
        return jsonify(error="Server error"), 500

if __name__ == '__main__':
    # create tables if they don't exist
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', 5000)), debug=os.getenv('FLASK_DEBUG', 'false').lower() == 'true')

