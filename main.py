from flask import Flask, render_template, request, redirect, url_for
from flask_dance.contrib.google import make_google_blueprint, google
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
from config.logging_config import setup_logging
from config.mysql import Config
from config.models import db, ScheduledEmail
from routes import MailerSender, MailerTester
from datetime import datetime
from sqlalchemy import text
from flask import current_app
import atexit
import pytz
import os

load_dotenv()

app = Flask(__name__)

setup_logging(app)

app.secret_key = os.getenv("FLASK_SECRET_KEY")

google_bp = make_google_blueprint(
    client_id=os.getenv("GOOGLE_OAUTH_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_OAUTH_CLIENT_SECRET"),
    scope=[
    "openid",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/gmail.send"
    ],
    redirect_url="http://127.0.0.1:5000/login/google/authorized",
    offline=True,
    reprompt_consent=True
)
app.register_blueprint(google_bp, url_prefix="/login")

app.config.from_object(Config)

db.init_app(app)

try:
    with app.app_context():
        with db.engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            app.logger.info(f"✅ Database connection successful: {result.fetchone()}")
        db.create_all()
except Exception as e:
    app.logger.warning(f"❌ Database connection failed: {e}")

scheduler = BackgroundScheduler(timezone=pytz.timezone('Africa/Casablanca'))

def init_scheduler(app):
    scheduler.app = app 
    
    if not scheduler.running:
        scheduler.start()
        app.logger.info("✅ Background scheduler started")

def send_scheduled_email(sender_email, job_id):
    app = scheduler.app
    
    with app.app_context():
        email = ScheduledEmail.query.get(job_id)
        
        if not email or email.status != "pending":
            current_app.logger.warning(f"Email {job_id} not found or already processed")
            return 
        
        if not email.body and email.prompt:
            try:
                email.body = MailerSender.generate_email(
                    sender_email, 
                    email.to_email, 
                    email.subject, 
                    email.prompt
                )
                db.session.commit()
            
            except Exception as e:
                current_app.logger.error(f"Failed to generate email: {e}")
                email.status = 'failed'
                db.session.commit()
                return
        
        try:
            result = MailerSender.send_email(
                email.to_email, 
                email.subject, 
                email.body, 
                google_bp
            )
            email.status='sent'
            current_app.logger.info(f"✅ Scheduled email {job_id} sent successfully")
        
        except Exception as e:
            email.status='failed'
            current_app.logger.error(f"❌ Failed to send scheduled email {job_id}: {e}")
        
        db.session.commit()

def schedule_email(sender_email, job_id, send_at):
    scheduler.add_job(
        send_scheduled_email,
        trigger="date",
        run_date=send_at,
        args=[sender_email, job_id],
        id=str(job_id),
        replace_existing=True,
        misfire_grace_time=3600
    )
    current_app.logger.info(f"📅 Scheduled email {job_id} for {send_at}")

init_scheduler(app)
atexit.register(lambda: scheduler.shutdown())

@app.route('/')
def homepage():
    app.logger.info('Homepage accessed')
    return render_template("homepage.html", 
                            title="SpamGuardMailer - Home",
                            custom_css = "homepage")

@app.route('/detect-spam', methods=['POST', 'GET'])
def Detect_spam():
    app.logger.info('MailerTester page accessed')
    
    if request.method == 'POST':
        app.logger.info('MailerTester: Rapport generated')
        email = request.form.get('email', '').strip()
        
        if not email:
            app.logger.warning('Empty email submitted')
            return render_template("detect_spam.html", 
                                title="SpamGuardMailer - MailerTester",
                                error="Please enter an email to analyze",
                                custom_css="detect_spam")
        
        try:
            rapport = MailerTester.naive_bayes_classifier(email)
            app.logger.info(f"Classification result: {rapport['Label']} ({rapport['Confidence']} confidence)")
            return render_template("rapport.html", 
                                title="SpamGuardMailer - MailerTester:Rapport",
                                rapport=rapport,
                                email=email,
                                custom_css="rapport")
        
        except Exception as e:
            app.logger.error(f"Classification error: {str(e)}")
            return render_template("detect_spam.html",
                                title="SpamGuardMailer - MailerTester", 
                                error="An error occurred during analysis",
                                custom_css="detect_spam")
    
    return render_template("detect_spam.html",
                            title="SpamGuardMailer - MailerTester",
                            custom_css="detect_spam")

@app.route("/login")
def login():
    if not google.authorized:
        return redirect(url_for("google.login"))
    
    resp = google.get("/oauth2/v2/userinfo")
    
    if not resp.ok:
        app.logger.error("Failed to fetch user info from Google")
        return redirect(url_for("google.login"))
    
    user = resp.json()
    email = user.get("email", "Unknown")
    app.logger.info(f"{email} Logged in successfully")
    return redirect(url_for("Send_email"))

@app.route('/send-email', methods=['GET', 'POST'])
def Send_email():
    if not google.authorized:
        return redirect(url_for("google.login"))
    
    app.logger.info('MailerSender page accessed')
    resp = google.get("/oauth2/v2/userinfo")
    
    if not resp.ok:
        return redirect(url_for("google.login"))
    
    user = resp.json()
    
    if request.method == 'POST':
        # This handles the "Edit" button from preview page
        to = request.form.get('to', '')
        subject = request.form.get('subject', '')
        return render_template(
            "send_email.html",
            title="SpamGuardMailer - MailerSender",
            user=user,
            to=to,
            subject=subject,
            custom_css="send_email"
        )
    
    return render_template(
        "send_email.html",
        title="SpamGuardMailer - MailerSender",
        user=user,
        custom_css="send_email"
    )

@app.route('/generate-email', methods=['GET', 'POST'])
def generate_email():
    if not google.authorized:
        return redirect(url_for("google.login"))
    
    resp = google.get("/oauth2/v2/userinfo")
    
    if not resp.ok:
        return redirect(url_for("google.login"))
    
    user = resp.json()
    to = request.form.get('to', '').strip()
    subject = request.form.get('subject', '').strip()
    prompt = request.form.get('prompt', '').strip()
    
    if not to or not subject or not prompt:
        return render_template(
            "send_email.html",
            title="SpamGuardMailer - MailerSender",
            user=user,
            error="Please fill in all fields",
            custom_css="send_email"
        )
    
    try:
        sender_email = user.get('email', 'User')
        app.logger.info(f'generate-email in process for {sender_email}')
        body = MailerSender.generate_email(sender_email, to, subject, prompt)
        return render_template(
            "preview_email.html",
            title="SpamGuardMailer - Preview",
            sender_email=sender_email,
            to=to,
            subject=subject,
            body=body,
            custom_css="preview_email"
        )
    
    except Exception as e:
        app.logger.error(f"Email generation error: {str(e)}")
        return render_template(
            "send_email.html",
            title="SpamGuardMailer - MailerSender",
            user=user,
            error=f"Failed to generate email: {str(e)}",
            custom_css="send_email"
        )

@app.route('/send-email-confirm', methods=['GET', 'POST'])
def send_email_confirm():
    if not google.authorized:
        return redirect(url_for("google.login"))
    
    resp = google.get("/oauth2/v2/userinfo")
    
    if not resp.ok:
        return redirect(url_for("google.login"))
    
    user = resp.json()
    to = request.form.get('to', '').strip()
    subject = request.form.get('subject', '').strip()
    body = request.form.get('body', '').strip()
    
    if not all([to, subject, body]):
        return redirect(url_for('Send_email'))
    
    try:
        result = MailerSender.send_email(to, subject, body, google_bp)
        app.logger.info(f"MailerSender result: {result}")
        return render_template(
            "successful.html",
            title="SpamGuardMailer - Sent",
            message="Your email has been delivered securely via Gmail.",
            to=to,
        )
    
    except Exception as e:
        app.logger.error(f"MailerSender error: {str(e)}")
        return render_template(
            "send_email.html",
            title="SpamGuardMailer - MailerSender",
            user=user,
            error=f"Failed to send: {str(e)}",
            custom_css="send_email"
        )

@app.route("/schedule", methods=['GET', 'POST'])
def schedule():
    if not google.authorized:
        return redirect(url_for("google.login"))
    
    app.logger.info('MailerScheduler page accessed')
    resp = google.get("/oauth2/v2/userinfo")
    
    if not resp.ok:
        return redirect(url_for("google.login"))
    
    user = resp.json()
    sender_email = user.get('email')
    
    if request.method == 'GET':
        to = request.args.get('to', '')
        subject = request.args.get('subject', '')
        body = request.args.get('body', '')
        return render_template(
            "schedule_email.html",
            title="SpamGuardMailer - MailerScheduler",
            user=user,
            to=to,
            subject=subject,
            body=body,
            custom_css="schedule_email"
        )
    
    if request.method == 'POST' and 'send_at' not in request.form:
        to = request.form.get('to', '').strip()
        subject = request.form.get('subject', '').strip()
        body = request.form.get('body', '').strip()
        send_at  = request.form.get('send_at', '')
        return render_template(
            "schedule_email.html",
            title="SpamGuardMailer - MailerScheduler",
            user=user,
            to=to,
            subject=subject,
            body=body,
            custom_css="schedule_email"
        )
    
    to = request.form.get('to', '').strip()
    subject = request.form.get('subject', '').strip()
    body = request.form.get('body', '').strip()
    send_at_str = request.form.get('send_at', '').strip()
    
    if not send_at_str:
        return render_template(
            "schedule_email.html",
            title="SpamGuardMailer - MailerScheduler",
            user=user,
            to=to,
            subject=subject,
            body=body,
            error="Please select when to send the email",
            custom_css="schedule_email"
        )
    
    try:
        send_at = datetime.strptime(send_at_str, '%Y-%m-%dT%H:%M')
    
    except ValueError:
        return render_template(
            "schedule_email.html",
            title="SpamGuardMailer - MailerScheduler",
            user=user,
            to=to,
            subject=subject,
            body=body,
            error="Invalid date format",
            custom_css="schedule_email"
        )
    
    if send_at < datetime.now():
        return render_template(
            "schedule_email.html",
            title="SpamGuardMailer - MailerScheduler",
            user=user,
            to=to,
            subject=subject,
            body=body,
            error="Please select a future date and time",
            custom_css="schedule_email"
        )
    
    email = ScheduledEmail(
        sender_email=sender_email,
        to_email=to,
        subject=subject,
        body=body,
        send_at=send_at
    )
    db.session.add(email)
    db.session.commit()
    schedule_email(sender_email, email.id, send_at)
    return render_template(
        "successful.html",
        title="SpamGuardMailer - Scheduled",
        to=to,
        message="Your email is queued and will be sent automatically.",
        schedule_time=send_at.strftime("%B %d, %Y at %I:%M %p"),
    )

@app.errorhandler(404)
def not_found(error):
    app.logger.warning(f"404 error: {request.url}")
    return render_template("error.html", 
                            error_code=404,
                            error_title="SpamGuardMailer - Page Not Found",
                            error_message="Oops! The page you're looking for seems to have vanished into the spam folder."), 404

@app.errorhandler(500)
def server_error(error):
    app.logger.error(f"Server error: {error}", exc_info=True)
    return render_template("error.html",
                            error_code=500,
                            error_title="SpamGuardMailer - Server Error",
                            error_message="Something went wrong on our end. Our team of spam-fighting mathematicians is on it!"), 500

if __name__ == '__main__' :
    app.run(host="127.0.0.1", port=5000, debug=True)
