from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)

import os
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import numpy as np
import pandas as pd
import joblib
from flask_migrate import Migrate
from werkzeug.utils import secure_filename

from datetime import timedelta
from datetime import datetime
from flask_migrate import Migrate
import os
from flask import Flask
from flask_mail import Mail, Message as MailMessage
import pyotp
from flask import session, flash, request, jsonify, redirect, url_for
from flask_mail import Message

app = Flask(__name__)
from models import db, User, Review, Schedule, Payment, Message


app.config["SECRET_KEY"] = "supersecretkey"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
UPLOAD_FOLDER = os.path.join("static", "uploads")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
cardio_model = joblib.load("models/cardio_model.pkl")
stroke_model = joblib.load("models/stroke_model.pkl")
scaler = joblib.load("models/scaler.pkl")
db.init_app(app)
migrate = Migrate(app, db)

with app.app_context():

    db.create_all()


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route("/")
def land():
    return render_template("home/landing.html")


@app.route("/home")
@login_required
def home():
    if current_user.role == "Admin":
        return redirect(url_for("admin_dashboard"))

    elif current_user.role == "Family":
        return render_template("home/famhome.html", family=current_user)

    elif current_user.role == "Caregiver":

        upcoming_schedules = Schedule.query.filter(
            Schedule.caregiver_id == current_user.id,
            Schedule.status == "accepted",
            Schedule.start_time > datetime.now(),
        ).all()

        new_schedule_requests = Schedule.query.filter(
            Schedule.caregiver_id == current_user.id, Schedule.status == "scheduled"
        ).all()

        if upcoming_schedules:
            flash("📅 You have upcoming caregiving sessions!", "info")

        if new_schedule_requests:
            flash(
                f"🛎️ You have {len(new_schedule_requests)} new schedule request(s) awaiting your response.",
                "warning",
            )

        return render_template("home/cghome.html", caregiver=current_user)


@app.route("/caregiver/reply_review/<int:review_id>", methods=["POST"])
@login_required
def reply_to_review(review_id):
    if current_user.role != "Caregiver":
        flash("Access denied.", "danger")
        return redirect(url_for("home"))

    review = Review.query.get_or_404(review_id)
    if review.caregiver_id != current_user.id:
        flash("You can only reply to your own reviews.", "warning")
        return redirect(url_for("caregiver_reviews"))

    reply = request.form.get("reply_text")
    review.reply_text = reply
    db.session.commit()
    flash("Reply submitted successfully!", "success")
    return redirect(url_for("caregiver_reviews"))


@app.route("/caregiver/reviews")
@login_required
def caregiver_reviews():
    if current_user.role != "Caregiver":
        flash("Access denied.", "danger")
        return redirect(url_for("home"))

    reviews = current_user.reviews_received
    return render_template("home/reviews.html", reviews=reviews)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        existing_user = User.query.filter_by(username=username).first()

        if existing_user:
            flash("Username already exists. Please choose a different one.", "danger")
            return render_template("home/register.html")

        password = generate_password_hash(
            request.form["password"], method="pbkdf2:sha256"
        )
        role = request.form["role"]
        phone = request.form.get("phone")
        location = request.form.get("location")
        gender = request.form.get("gender")
        age = request.form.get("age")

        if role == "Caregiver":
            experience = request.form.get("experience")
            certifications = request.form.get("certifications")
            specialized_skills_list = request.form.getlist("specialized_skills[]")
            specialized_skills = (
                ",".join(specialized_skills_list) if specialized_skills_list else None
            )
            availability = request.form.get("availability")
            gender_preference = request.form.get("gender_preference")
            hourly_rate = request.form.get("hourly_rate")

            experience_file = request.files.get("experience_file")
            filename = None
            if experience_file:
                filename = f"uploads/{experience_file.filename}"
                experience_file.save(os.path.join("static", filename))

            new_user = User(
                username=username,
                password=password,
                role=role,
                phone=phone,
                location=location,
                gender=gender,
                age=int(age) if age else None,
                experience=experience,
                certifications=certifications,
                specialized_skills=specialized_skills,
                experience_file=filename,
                availability=availability,
                gender_preference=gender_preference,
                hourly_rate=float(hourly_rate) if hourly_rate else None,
                status="pending",
            )
        else:
            new_user = User(
                username=username,
                password=password,
                role=role,
                phone=phone,
                location=location,
                gender=gender,
                age=int(age) if age else None,
                status="approved",
            )

        db.session.add(new_user)
        db.session.commit()
        flash(
            "Registration submitted. Caregiver accounts require admin approval.",
            "success",
        )
        return redirect(url_for("login"))

    return render_template("home/register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            if user.role == "Caregiver" and user.status == "pending":
                flash("Your account is pending approval by the admin.", "warning")
                return redirect(url_for("login"))
            elif user.role == "Caregiver" and user.status == "rejected":
                flash("Your caregiver registration was rejected.", "danger")
                return redirect(url_for("login"))
            login_user(user)
            return redirect(url_for("home"))
        else:
            flash("Invalid username or password", "danger")
    return render_template("login.html")


@app.route("/admin_dashboard")
@login_required
def admin_dashboard():
    if current_user.role != "Admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    pending_caregivers = User.query.filter_by(role="Caregiver", status="pending").all()
    approved_caregivers = User.query.filter_by(
        role="Caregiver", status="approved"
    ).all()

    return render_template(
        "admin_dashboard.html",
        pending_caregivers=pending_caregivers,
        approved_caregivers=approved_caregivers,
    )


@app.route("/approve_caregiver/<int:user_id>")
@login_required
def approve_caregiver(user_id):
    if current_user.role != "Admin":
        flash("Unauthorized action!", "danger")
        return redirect(url_for("home"))

    caregiver = User.query.get(user_id)
    if caregiver and caregiver.role == "Caregiver":
        caregiver.status = "approved"
        db.session.commit()
        flash(f"Caregiver {caregiver.username} approved!", "success")

    return redirect(url_for("admin_dashboard"))


@app.route("/reject_caregiver/<int:user_id>")
@login_required
def reject_caregiver(user_id):
    if current_user.role != "Admin":
        flash("Unauthorized action!", "danger")
        return redirect(url_for("home"))

    caregiver = User.query.get(user_id)
    if caregiver and caregiver.role == "Caregiver":
        caregiver.status = "rejected"
        db.session.commit()
        flash(f"Caregiver {caregiver.username} rejected.", "danger")

    return redirect(url_for("admin_dashboard"))


@app.route("/search_caregivers", methods=["GET", "POST"])
@login_required
def search_caregivers():
    if current_user.role != "Family":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    caregivers = User.query.filter_by(role="Caregiver", status="approved").all()

    if request.method == "POST":
        experience = request.form.get("experience")
        certifications = request.form.get("certifications")
        specialized_skills = request.form.getlist("specialized_skills")
        availability = request.form.get("availability")
        location = request.form.get("location")
        gender_preference = request.form.get("gender_preference")
        hourly_rate = request.form.get("hourly_rate")

        query = User.query.filter_by(role="Caregiver", status="approved")

        if experience:
            query = query.filter(User.experience >= int(experience))
        if certifications:
            query = query.filter(User.certifications.ilike(f"%{certifications}%"))
        if specialized_skills:
            for skill in specialized_skills:
                query = query.filter(User.specialized_skills.ilike(f"%{skill}%"))
        if availability:
            query = query.filter(User.availability == availability)
        if location:
            query = query.filter(User.location.ilike(f"%{location}%"))
        if gender_preference:
            query = query.filter(User.gender_preference == gender_preference)
        if hourly_rate:
            query = query.filter(User.hourly_rate <= float(hourly_rate))

        caregivers = query.all()

    return render_template("home/searchcg.html", caregivers=caregivers)


@app.route("/caregiver/<int:caregiver_id>/review", methods=["POST"])
@login_required
def submit_review(caregiver_id):
    if current_user.role != "Family":
        flash("Only Family users can submit reviews.", "danger")
        return redirect(url_for("home"))

    print("Form Data:", request.form)

    try:
        rating = int(request.form["rating"])
        review_text = request.form.get("review_text", "").strip()
    except (KeyError, ValueError) as e:
        flash("Invalid input for review.", "danger")
        return redirect(url_for("view_caregiver", caregiver_id=caregiver_id))

    existing_review = Review.query.filter_by(
        family_user_id=current_user.id, caregiver_id=caregiver_id
    ).first()
    if existing_review:
        flash("You have already reviewed this caregiver.", "warning")
        return redirect(url_for("view_caregiver", caregiver_id=caregiver_id))

    new_review = Review(
        caregiver_id=caregiver_id,
        family_user_id=current_user.id,
        rating=rating,
        review_text=review_text,
    )

    try:
        db.session.add(new_review)
        db.session.commit()
        flash("Review submitted successfully!", "success")
    except Exception as e:
        db.session.rollback()
        print("Database Error:", str(e))
        flash("An error occurred. Please try again.", "danger")

    return redirect(url_for("view_caregiver", caregiver_id=caregiver_id))


"""@app.route("/caregiver/<int:caregiver_id>", methods=["GET"])
@login_required
def view_caregiver(caregiver_id):
    caregivers = User.query.filter_by(role="Caregiver").all()
    reviews = Review.query.filter_by(caregiver_id=caregiver_id).all()
    avg_rating = np.mean([review.rating for review in reviews]) if reviews else 0
    print("Caregivers Data:", caregivers)
    return render_template(
        "home/caregiver_profile.html",
        caregivers=caregivers,
        reviews=reviews,
        avg_rating=avg_rating,
    )"""


@app.route("/caregiver/<int:caregiver_id>", methods=["GET"])
@login_required
def view_caregiver(caregiver_id):
    caregiver = User.query.filter_by(id=caregiver_id, role="Caregiver").first()
    if not caregiver:
        flash("Caregiver not found.", "danger")
        return redirect(url_for("home"))

    reviews = Review.query.filter_by(caregiver_id=caregiver_id).all()
    avg_rating = np.mean([review.rating for review in reviews]) if reviews else 0

    print("Reviews found:", reviews)

    return render_template(
        "home/caregiver_profile.html",
        caregiver=caregiver,
        reviews=reviews,
        avg_rating=avg_rating,
    )


@app.route("/update_availability", methods=["GET", "POST"])
@login_required
def update_availability():
    if current_user.role != "Caregiver":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    if request.method == "POST":
        availability = request.form["availability"]

        try:

            datetime.strptime(availability, "%Y-%m-%dT%H:%M")
            current_user.availability = availability
            db.session.commit()
            flash("Availability updated successfully!", "success")
        except ValueError:
            flash(
                "Invalid availability format. Please use 'YYYY-MM-DDTHH:MM' format.",
                "danger",
            )

        return redirect(url_for("home"))

    return render_template("home/update_availability.html")


@app.route("/schedule_session", methods=["GET", "POST"])
@login_required
def schedule_session():
    if current_user.role != "Family":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    caregivers = User.query.filter_by(role="Caregiver", status="approved").all()
    preselected_caregiver_id = request.args.get("caregiver_id", type=int)

    if request.method == "POST":
        caregiver_id = int(request.form["caregiver_id"])
        start_time = datetime.strptime(request.form["start_time"], "%Y-%m-%dT%H:%M")
        end_time = datetime.strptime(request.form["end_time"], "%Y-%m-%dT%H:%M")
        caregiver = User.query.get(caregiver_id)

        if (
            caregiver
            and caregiver.availability
            and start_time
            >= datetime.strptime(caregiver.availability, "%Y-%m-%dT%H:%M")
        ):
            new_schedule = Schedule(
                caregiver_id=caregiver.id,
                family_user_id=current_user.id,
                start_time=start_time,
                end_time=end_time,
            )
            db.session.add(new_schedule)
            db.session.commit()

            return redirect(url_for("home"))
        else:
            flash("The caregiver is not available at this time.", "danger")
            return redirect(url_for("schedule_session"))

    return render_template(
        "home/schedule_session.html",
        caregivers=caregivers,
        preselected_caregiver_id=preselected_caregiver_id,
    )


@app.route("/view_family_schedule", methods=["GET", "POST"])
@login_required
def view_family_schedule():
    if current_user.role != "Family":
        flash("Unauthorized access!", "danger")

        return redirect(url_for("home"))
    caregiver = User.query.get_or_404(current_user.id)

    family_schedules = Schedule.query.filter(
        Schedule.family_user_id == current_user.id,
        Schedule.status.in_(["scheduled", "accepted", "paid"]),
    ).all()

    print("Retrieved schedules for family:", len(family_schedules))
    for s in family_schedules:
        print(f"ID: {s.id}, Status: {s.status}, Caregiver ID: {s.caregiver_id}")

    return render_template(
        "/home/famindex.html", schedules=family_schedules, caregiver=caregiver
    )


@app.route("/cancel_schedule/<int:schedule_id>", methods=["POST"])
@login_required
def cancel_schedule(schedule_id):
    schedule = Schedule.query.get_or_404(schedule_id)

    if current_user.id != schedule.family_user_id:
        flash("You are not authorized to cancel this schedule.", "danger")
        return redirect(url_for("view_family_schedule"))

    if schedule.status != "scheduled":
        flash("You can only cancel bookings that haven't been accepted yet.", "warning")
        return redirect(url_for("view_family_schedule"))

    schedule.status = "cancelled"
    db.session.commit()
    flash("Booking cancelled successfully.", "info")
    return redirect(url_for("view_family_schedule"))


@app.route("/view_caregiver_schedule", methods=["GET"])
@login_required
def view_caregiver_schedule():
    if current_user.role != "Caregiver":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    caregiver_schedules = (
        db.session.query(Schedule)
        .outerjoin(Payment, Schedule.id == Payment.schedule_id)
        .filter(
            Schedule.caregiver_id == current_user.id,
            Schedule.status.in_(["scheduled", "accepted"]),
            db.or_(Payment.id == None, Payment.status != "paid"),
        )
        .all()
    )

    return render_template("home/indexcg.html", schedules=caregiver_schedules)


from flask_login import login_required, current_user


@app.route("/history")
@login_required
def view_schedule_history():
    if current_user.role == "Caregiver":

        approved_schedules = (
            db.session.query(Schedule)
            .join(Payment, Payment.schedule_id == Schedule.id)
            .filter(
                Payment.status == "approved", Schedule.caregiver_id == current_user.id
            )
            .all()
        )
    elif current_user.role == "Family":

        approved_schedules = (
            db.session.query(Schedule)
            .join(Payment, Payment.schedule_id == Schedule.id)
            .filter(
                Payment.status == "approved", Schedule.family_user_id == current_user.id
            )
            .all()
        )
    elif current_user.role == "Admin":

        approved_schedules = (
            db.session.query(Schedule)
            .join(Payment, Payment.schedule_id == Schedule.id)
            .filter(Payment.status == "approved")
            .all()
        )
    else:

        approved_schedules = []

    return render_template("home/history.html", schedules=approved_schedules)


@app.route("/update_profile", methods=["GET", "POST"])
@login_required
def update_profile():
    if request.method == "POST":
        current_user.username = request.form["username"]
        current_user.email = request.form["email"]

        certification_file = request.files.get("certification")
        if certification_file and certification_file.filename:
            cert_filename = secure_filename(certification_file.filename)
            cert_path = os.path.join(app.config["UPLOAD_FOLDER"], cert_filename)
            certification_file.save(cert_path)
            current_user.certifications = f"uploads/{cert_filename}"

        experience_file = request.files.get("experience")
        if experience_file and experience_file.filename:
            exp_filename = secure_filename(experience_file.filename)
            exp_path = os.path.join(app.config["UPLOAD_FOLDER"], exp_filename)
            experience_file.save(exp_path)
            current_user.experience_file = f"uploads/{exp_filename}"
        profile_picture = request.files.get("profile_picture")
        if profile_picture and profile_picture.filename:
            pic_filename = secure_filename(profile_picture.filename)
            pic_path = os.path.join(app.config["UPLOAD_FOLDER"], pic_filename)
            profile_picture.save(pic_path)
            current_user.profile_picture = f"uploads/{pic_filename}"

        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("update_profile"))

    return render_template("home/update_profile.html", user=current_user)


@app.route("/accept_schedule/<int:schedule_id>", methods=["POST"])
@login_required
def accept_schedule(schedule_id):
    if current_user.role != "Caregiver":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    schedule = Schedule.query.get(schedule_id)

    if not schedule:
        flash("Schedule not found!", "danger")
        return redirect(url_for("view_caregiver_schedule"))

    if schedule.caregiver_id != current_user.id:
        flash("Unauthorized action!", "danger")
        return redirect(url_for("view_caregiver_schedule"))

    schedule.status = "accepted"
    db.session.commit()

    flash("You have accepted the caregiving session.", "success")
    return redirect(url_for("view_caregiver_schedule"))


@app.route("/reject_schedule/<int:schedule_id>", methods=["POST"])
@login_required
def reject_schedule(schedule_id):
    if current_user.role != "Caregiver":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    schedule = Schedule.query.get(schedule_id)

    if not schedule:
        flash("Schedule not found!", "danger")
        return redirect(url_for("view_caregiver_schedule"))

    if schedule.caregiver_id != current_user.id:
        flash("Unauthorized action!", "danger")
        return redirect(url_for("view_caregiver_schedule"))

    schedule.status = "rejected"
    db.session.commit()

    flash("You have rejected the caregiving session.", "danger")
    return redirect(url_for("view_caregiver_schedule"))


@app.route("/request_payout/<int:schedule_id>", methods=["POST"])
@login_required
def request_payout(schedule_id):
    if current_user.role != "Caregiver":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    schedule = Schedule.query.get(schedule_id)
    if not schedule:
        flash("Schedule not found!", "danger")
        return redirect(url_for("view_caregiver_schedule"))

    if schedule.caregiver_id != current_user.id:
        flash("Unauthorized action!", "danger")
        return redirect(url_for("view_caregiver_schedule"))

    caregiver = User.query.get(current_user.id)
    if not caregiver.hourly_rate or caregiver.hourly_rate <= 0:
        flash("Invalid hourly rate. Please update your profile.", "danger")
        return redirect(url_for("view_caregiver_schedule"))

    duration = (schedule.end_time - schedule.start_time).total_seconds() / 3600
    if duration <= 0:
        flash("Invalid schedule time!", "danger")
        return redirect(url_for("view_caregiver_schedule"))

    amount = round(duration * caregiver.hourly_rate, 2)

    existing_payout = Payment.query.filter_by(schedule_id=schedule.id).first()
    if existing_payout:
        flash("Payout request already submitted for this schedule.", "warning")
        return redirect(url_for("view_caregiver_schedule"))

    new_payout = Payment(
        schedule_id=schedule.id,
        caregiver_id=current_user.id,
        amount=amount,
        status="pending",
    )
    db.session.add(new_payout)
    db.session.commit()

    flash(f"Payout request of ${amount} submitted!", "success")
    return redirect(url_for("view_earnings"))


@app.route("/calculate_payout/<int:schedule_id>", methods=["GET"])
@login_required
def calculate_payout(schedule_id):
    if current_user.role != "Caregiver":
        return jsonify({"error": "Unauthorized access"}), 403

    schedule = Schedule.query.get(schedule_id)
    if not schedule:
        return jsonify({"error": "Schedule not found"}), 404

    caregiver = User.query.get(current_user.id)
    if not caregiver.hourly_rate or caregiver.hourly_rate <= 0:
        return jsonify({"error": "Invalid hourly rate"}), 400

    duration = (schedule.end_time - schedule.start_time).total_seconds() / 3600
    if duration <= 0:
        return jsonify({"error": "Invalid schedule time"}), 400

    amount = round(duration * caregiver.hourly_rate, 2)

    return jsonify({"amount": amount})


def approve_payout(payment_id):
    if current_user.role != "Family":
        return jsonify({"status": "error", "message": "Unauthorized action!"}), 403

    payment = Payment.query.get(payment_id)
    if not payment or payment.status != "pending":
        return jsonify({"status": "error", "message": "Invalid payout request!"}), 400

    payment.status = "approved"
    payment.family_id = current_user.id
    db.session.commit()

    session.pop("otp_secret", None)
    session.pop("otp_email", None)

    return jsonify({"status": "success", "message": "Payout approved!"})


@app.route("/verify_otp/<int:payment_id>", methods=["POST"])
@login_required
def verify_otp(payment_id):
    data = request.get_json()
    entered_otp = data.get("otp")
    email = data.get("email")

    if "otp_secret" not in session or "otp_email" not in session:
        return (
            jsonify(
                {"status": "error", "message": "Session expired. Request a new OTP."}
            ),
            400,
        )

    if session["otp_email"] != email:
        return jsonify({"status": "error", "message": "Email mismatch!"}), 400

    totp = pyotp.TOTP(session["otp_secret"])

    print(f"🔹 Debug: Verifying OTP {entered_otp} for {email}")

    if totp.verify(entered_otp, valid_window=1):
        return approve_payout(payment_id)
    else:
        return jsonify({"status": "error", "message": "Invalid or expired OTP!"}), 400


def send_otp_to_user(email, otp):
    try:
        msg = Message(
            "Your OTP for Payout Approval",
            sender=app.config.get("MAIL_DEFAULT_SENDER", "barten2k20@gmail.com"),
            recipients=[email],
        )
        msg.body = f"Your OTP code is: {otp}. It is valid for 5 minutes."

        mail.send(msg)
        print(f"✅ OTP sent to {email}")
    except Exception as e:
        print(f"❌ Error sending email: {e}")


@app.route("/send_otp", methods=["POST"])
@login_required
def send_otp():
    data = request.get_json()
    email = data.get("email")

    if not email:
        return jsonify({"status": "error", "message": "Email is required!"}), 400

    otp_secret = pyotp.random_base32()
    session["otp_secret"] = otp_secret
    session["otp_email"] = email
    session.modified = True

    totp = pyotp.TOTP(otp_secret)
    otp = totp.now()

    print(f"🔹 Debug: Generated OTP {otp} for {email}")
    send_otp_to_user(email, otp)

    return jsonify({"status": "success", "message": "OTP sent successfully!"})


app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USERNAME"] = "barten2k20@gmail.com"
app.config["MAIL_PASSWORD"] = "mnkp hgaq mlaz dlwv"
app.config["MAIL_DEFAULT_SENDER"] = "barten2k20@gmail.com"


mail = Mail(app)


def send_otp_to_user(email, otp):
    try:
        msg = MailMessage(
            "Your OTP for Payout Approval",
            sender=app.config.get("MAIL_DEFAULT_SENDER", "barten2k20@gmail.com"),
            recipients=[email],
        )
        msg.body = f"Your OTP code is: {otp}. It is valid for 5 minutes."

        mail.send(msg)
        print(f"✅ OTP sent to {email}")
    except Exception as e:
        print(f"❌ Error sending email: {e}")


@app.route("/view_earnings")
@login_required
def view_earnings():
    total_earnings = get_total_earnings(current_user.id)

    if current_user.role != "Caregiver":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    earnings = Payment.query.filter_by(
        caregiver_id=current_user.id, status="approved"
    ).all()
    total_earnings = get_total_earnings(current_user.id)
    print("Total Earnings:", total_earnings)

    return render_template(
        "home/view_earnings.html", earnings=earnings, total_earnings=total_earnings
    )


@app.route("/view_pending_payouts")
@login_required
def view_pending_payouts():
    if current_user.role != "Family":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    pending_payouts = Payment.query.filter_by(status="pending").all()

    return render_template("home/pending_payouts.html", payouts=pending_payouts)


def get_total_earnings(caregiver_id):
    total = (
        db.session.query(db.func.sum(Payment.amount))
        .filter(
            Payment.caregiver_id == caregiver_id,
            Payment.status == "approved",
        )
        .scalar()
    )
    return total if total else 0.0


@app.route("/predict_cardio", methods=["POST", "GET"])
@login_required
def predict_cardio():
    if current_user.role != "Family":
        flash("Only Family users can access predictions.", "danger")
        return redirect(url_for("home"))

    try:

        age = int(request.form["age"])
        gender = int(request.form["gender"])
        height = float(request.form["height"])
        weight = float(request.form["weight"])
        ap_hi = int(request.form["ap_hi"])
        ap_lo = int(request.form["ap_lo"])
        cholesterol = int(request.form["cholesterol"])
        gluc = int(request.form["gluc"])
        smoke = int(request.form["smoke"])
        alco = int(request.form["alco"])
        active = int(request.form["active"])

        user_input = np.array(
            [
                [
                    age,
                    gender,
                    height,
                    weight,
                    ap_hi,
                    ap_lo,
                    cholesterol,
                    gluc,
                    smoke,
                    alco,
                    active,
                ]
            ]
        )

        prediction = cardio_model.predict(user_input)[0]
        result = "Risk Detected" if prediction == 1 else "No Risk"

        return render_template(
            "home/index1.html", cardio_result=result, stroke_result=None
        )

    except Exception as e:
        return render_template(
            "home/index1.html", cardio_result=f"Error: {str(e)}", stroke_result=None
        )


@app.route("/view_users")
@login_required
def view_users():
    if current_user.role != "Admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("home"))

    users = User.query.all()
    return render_template("home/view_users.html", users=users)


@app.route("/delete_user/<int:user_id>", methods=["POST"])
@login_required
def delete_user(user_id):
    if current_user.role != "Admin":
        flash("Unauthorized action!", "danger")
        return redirect(url_for("home"))

    user = User.query.get_or_404(user_id)

    Schedule.query.filter(
        (Schedule.caregiver_id == user.id) | (Schedule.family_user_id == user.id)
    ).delete()

    Payment.query.filter(
        (Payment.caregiver_id == user.id) | (Payment.family_id == user.id)
    ).delete()

    Message.query.filter(
        (Message.sender_id == user.id) | (Message.receiver_id == user.id)
    ).delete()

    Review.query.filter(
        (Review.caregiver_id == user.id) | (Review.family_user_id == user.id)
    ).delete()

    db.session.delete(user)
    db.session.commit()

    flash("User account deleted successfully.", "success")
    return redirect(url_for("view_users"))


@app.route("/delete_account", methods=["POST"])
@login_required
def delete_account():
    if current_user.role != "Caregiver":
        flash("Unauthorized action.", "danger")
        return redirect(url_for("dashboard"))

    Schedule.query.filter_by(caregiver_id=current_user.id).delete()
    Payment.query.filter_by(caregiver_id=current_user.id).delete()
    Message.query.filter(
        (Message.sender_id == current_user.id)
        | (Message.receiver_id == current_user.id)
    ).delete()
    Review.query.filter_by(caregiver_id=current_user.id).delete()

    user = User.query.get(current_user.id)
    db.session.delete(user)
    db.session.commit()

    logout_user()
    flash("Your account has been deleted successfully.", "success")
    return redirect(url_for("login"))


@app.route("/predict_stroke", methods=["POST", "GET"])
@login_required
def predict_stroke():
    if current_user.role != "Family":
        flash("Only Family users can access predictions.", "danger")
        return redirect(url_for("home"))

    try:

        stroke_model = joblib.load("models/stroke_model2.pkl")
        scaler = joblib.load("models/scaler2.pkl")

        gender = request.form["gender"]
        age = int(request.form["age"])
        ever_married = request.form["ever_married"]
        work_type = request.form["work_type"]
        residence_type = request.form["residence_type"]
        avg_glucose_level = float(request.form["avg_glucose_level"])
        bmi = float(request.form["bmi"])
        smoking_status = request.form["smoking_status"]

        print("\n🔹 Original Input Data:")
        print(
            f"Gender: {gender}, Age: {age}, Married: {ever_married}, Work: {work_type}, Residence: {residence_type}, Glucose: {avg_glucose_level}, BMI: {bmi}, Smoking: {smoking_status}\n"
        )

        mapping = {
            "gender": {"Male": 1, "Female": 0},
            "ever_married": {"Yes": 1, "No": 0},
            "work_type": {
                "Private": 0,
                "Self-employed": 1,
                "Govt_job": 2,
                "children": 3,
                "Never_worked": 4,
            },
            "Residence_type": {"Urban": 1, "Rural": 0},
            "smoking_status": {
                "never smoked": 0,
                "formerly smoked": 1,
                "smokes": 2,
                "unknown": 3,
            },
        }

        gender = mapping["gender"].get(gender, 0)
        ever_married = mapping["ever_married"].get(ever_married, 0)
        work_type = mapping["work_type"].get(work_type, 0)
        residence_type = mapping["Residence_type"].get(residence_type, 0)
        smoking_status = mapping["smoking_status"].get(smoking_status, 0)

        print("Encoded Input Values:")
        print(
            f"Gender: {gender}, Age: {age}, Married: {ever_married}, Work: {work_type}, Residence: {residence_type}, Glucose: {avg_glucose_level}, BMI: {bmi}, Smoking: {smoking_status}\n"
        )

        user_input = pd.DataFrame(
            [
                [
                    gender,
                    age,
                    ever_married,
                    work_type,
                    residence_type,
                    avg_glucose_level,
                    bmi,
                    smoking_status,
                ]
            ],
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

        user_input[["age", "avg_glucose_level", "bmi"]] = scaler.transform(
            user_input[["age", "avg_glucose_level", "bmi"]]
        )

        print(" Normalized Input Values:")
        print(user_input.to_string(index=False))

        prob = stroke_model.predict_proba(user_input)[0][1]
        threshold = 0.2
        prediction = "Risk Detected" if prob > threshold else "No Risk"

        print(f"\n Prediction Probability: {prob:.4f} (Threshold: {threshold})")
        print(f" Final Prediction: {prediction}\n")

        return render_template(
            "home/index2.html", stroke_result=prediction, cardio_result=None
        )

    except Exception as e:
        print(f" Error: {str(e)}")
        return render_template(
            "home/index2.html", stroke_result=f"Error: {str(e)}", cardio_result=None
        )


@app.route("/send_message", methods=["POST"])
@login_required
def send_message():
    """Allows a caregiver or family user to send a message"""
    data = request.json
    receiver_id = data.get("receiver_id")
    message_text = data.get("message_text")

    if not receiver_id or not message_text:
        return jsonify({"error": "Receiver ID and message text are required"}), 400

    receiver = User.query.get(receiver_id)
    if not receiver:
        return jsonify({"error": "Receiver not found"}), 404

    new_message = Message(
        sender_id=current_user.id,
        receiver_id=receiver_id,
        message_text=message_text,
        timestamp=datetime.utcnow(),
    )
    db.session.add(new_message)
    db.session.commit()

    return jsonify({"message": "Message sent successfully"}), 201


@app.route("/get_messages/<int:user_id>", methods=["GET"])
@login_required
def get_messages(user_id):
    """Retrieves all messages between the current user and another user"""
    messages = (
        Message.query.filter(
            ((Message.sender_id == current_user.id) & (Message.receiver_id == user_id))
            | (
                (Message.sender_id == user_id)
                & (Message.receiver_id == current_user.id)
            )
        )
        .order_by(Message.timestamp.asc())
        .all()
    )

    message_list = [
        {
            "id": msg.id,
            "sender_id": msg.sender_id,
            "receiver_id": msg.receiver_id,
            "message_text": msg.message_text,
            "timestamp": msg.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        }
        for msg in messages
    ]

    return jsonify({"messages": message_list}), 200


@app.route("/inbox")
@login_required
def inbox_page():
    """Renders the inbox page with conversations"""
    sent_messages = (
        Message.query.filter_by(sender_id=current_user.id)
        .order_by(Message.timestamp.desc())
        .all()
    )
    received_messages = (
        Message.query.filter_by(receiver_id=current_user.id)
        .order_by(Message.timestamp.desc())
        .all()
    )

    conversation_users = set()
    for msg in sent_messages + received_messages:
        conversation_users.add(msg.sender_id)
        conversation_users.add(msg.receiver_id)

    conversation_users.discard(current_user.id)

    conversations = []
    for user_id in conversation_users:
        user = User.query.get(user_id)
        last_message = (
            Message.query.filter(
                (
                    (Message.sender_id == current_user.id)
                    & (Message.receiver_id == user_id)
                )
                | (
                    (Message.sender_id == user_id)
                    & (Message.receiver_id == current_user.id)
                )
            )
            .order_by(Message.timestamp.desc())
            .first()
        )
        conversations.append(
            {
                "user_id": user.id,
                "username": user.username,
                "last_message": last_message.message_text if last_message else "",
                "timestamp": (
                    last_message.timestamp.strftime("%Y-%m-%d %H:%M:%S")
                    if last_message
                    else ""
                ),
            }
        )

    return render_template("home/inbox.html", conversations=conversations)


@app.route("/chat/<int:user_id>")
@login_required
def chat(user_id):
    """Displays chat messages with a specific user"""
    recipient = User.query.get(user_id)
    if not recipient:
        return "User not found", 404

    messages = (
        Message.query.filter(
            ((Message.sender_id == current_user.id) & (Message.receiver_id == user_id))
            | (
                (Message.sender_id == user_id)
                & (Message.receiver_id == current_user.id)
            )
        )
        .order_by(Message.timestamp.asc())
        .all()
    )

    return render_template("home/chat.html", recipient=recipient, messages=messages)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("land"))


@app.route("/pay")
@login_required
def payment():

    return render_template("home/payment.html")


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
