from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import timedelta
from datetime import datetime

db = SQLAlchemy()


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(50), nullable=False) 
    status = db.Column(
        db.String(50), default="pending"
    ) 


    phone = db.Column(db.String(20), nullable=True)
    location = db.Column(db.String(200), nullable=True)
    gender = db.Column(db.String(50), nullable=True)
    age = db.Column(db.Integer, nullable=True)
    profile_picture = db.Column(db.String(300), nullable=True)

    experience = db.Column(db.Integer, nullable=True)
    certifications = db.Column(db.String(500), nullable=True)
    experience_file = db.Column(db.String(300), nullable=True)
    specialized_skills = db.Column(db.String(500), nullable=True)
    availability = db.Column(db.String(100), nullable=True)
    gender_preference = db.Column(db.String(50), nullable=True)
    hourly_rate = db.Column(db.Float, nullable=True)


class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    caregiver_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    family_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False) 
    review_text = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

    caregiver = db.relationship(
        "User", foreign_keys=[caregiver_id], backref="reviews_received"
    )
    family_user = db.relationship("User", foreign_keys=[family_user_id])


class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    caregiver_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    family_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(50), default="scheduled")
    caregiver = db.relationship("User", foreign_keys=[caregiver_id])
    family_user = db.relationship("User", foreign_keys=[family_user_id])


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(
        db.Integer, db.ForeignKey("schedule.id"), nullable=False
    ) 
    caregiver_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    family_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=True
    ) 
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default="pending")
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"), nullable=False)

    caregiver = db.relationship("User", foreign_keys=[caregiver_id])
    family = db.relationship("User", foreign_keys=[family_id])
    schedule = db.relationship(
        "Schedule", backref="payments"
    )  
    job = db.relationship("Job", foreign_keys=[job_id])


class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    family_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(200), nullable=True)
    posted_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50), default="open")  

    family_user = db.relationship("User", foreign_keys=[family_user_id], backref="jobs")


class JobApplication(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"), nullable=False)
    caregiver_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(
        db.String(50), default="pending"
    ) 
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)

    job = db.relationship("Job", backref="applications")
    caregiver = db.relationship("User", foreign_keys=[caregiver_id])
