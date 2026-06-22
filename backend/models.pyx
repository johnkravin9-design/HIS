from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='field_worker')
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20))
    location = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    beneficiaries = db.relationship('Beneficiary', backref='registrar', lazy=True)
    distributions = db.relationship('Distribution', backref='distributor', lazy=True)
    health_visits = db.relationship('HealthVisit', backref='field_worker', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'full_name': self.full_name,
            'phone': self.phone,
            'location': self.location,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Beneficiary(db.Model):
    __tablename__ = 'beneficiaries'
    id = db.Column(db.Integer, primary_key=True)
    beneficiary_id = db.Column(db.String(20), unique=True, nullable=False)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(10))
    phone = db.Column(db.String(20))
    address = db.Column(db.String(200))
    state = db.Column(db.String(80))
    lga = db.Column(db.String(80))
    ward = db.Column(db.String(80))
    household_size = db.Column(db.Integer)
    program_type = db.Column(db.String(50))
    status = db.Column(db.String(20), default='active')
    registered_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    synced = db.Column(db.Boolean, default=True)
    device_id = db.Column(db.String(100))
    distributions = db.relationship('Distribution', backref='beneficiary', lazy=True)
    health_visits = db.relationship('HealthVisit', backref='beneficiary', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'beneficiary_id': self.beneficiary_id,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'full_name': f"{self.first_name} {self.last_name}",
            'date_of_birth': self.date_of_birth.isoformat() if self.date_of_birth else None,
            'gender': self.gender,
            'phone': self.phone,
            'address': self.address,
            'state': self.state,
            'lga': self.lga,
            'ward': self.ward,
            'household_size': self.household_size,
            'program_type': self.program_type,
            'status': self.status,
            'registered_by': self.registered_by,
            'registered_at': self.registered_at.isoformat() if self.registered_at else None
        }


class Distribution(db.Model):
    __tablename__ = 'distributions'
    id = db.Column(db.Integer, primary_key=True)
    distribution_id = db.Column(db.String(20), unique=True, nullable=False)
    beneficiary_id = db.Column(db.Integer, db.ForeignKey('beneficiaries.id'), nullable=False)
    aid_type = db.Column(db.String(50))
    amount = db.Column(db.Float)
    quantity = db.Column(db.String(100))
    distribution_date = db.Column(db.DateTime, default=datetime.utcnow)
    location = db.Column(db.String(200))
    distributed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    cycle = db.Column(db.String(20))
    verified = db.Column(db.Boolean, default=False)
    notes = db.Column(db.Text)
    synced = db.Column(db.Boolean, default=True)
    device_id = db.Column(db.String(100))

    def to_dict(self):
        return {
            'id': self.id,
            'distribution_id': self.distribution_id,
            'beneficiary_id': self.beneficiary_id,
            'aid_type': self.aid_type,
            'amount': self.amount,
            'quantity': self.quantity,
            'distribution_date': self.distribution_date.isoformat() if self.distribution_date else None,
            'location': self.location,
            'distributed_by': self.distributed_by,
            'cycle': self.cycle,
            'verified': self.verified,
            'notes': self.notes
        }


class HealthVisit(db.Model):
    __tablename__ = 'health_visits'
    id = db.Column(db.Integer, primary_key=True)
    visit_id = db.Column(db.String(20), unique=True, nullable=False)
    beneficiary_id = db.Column(db.Integer, db.ForeignKey('beneficiaries.id'), nullable=False)
    visit_date = db.Column(db.DateTime, default=datetime.utcnow)
    weight_kg = db.Column(db.Float)
    height_cm = db.Column(db.Float)
    muac_cm = db.Column(db.Float)
    nutrition_status = db.Column(db.String(30))
    symptoms = db.Column(db.Text)
    treatment_given = db.Column(db.Text)
    referral = db.Column(db.Boolean, default=False)
    referral_facility = db.Column(db.String(200))
    next_visit_date = db.Column(db.Date)
    field_worker_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    notes = db.Column(db.Text)
    synced = db.Column(db.Boolean, default=True)
    device_id = db.Column(db.String(100))

    def to_dict(self):
        return {
            'id': self.id,
            'visit_id': self.visit_id,
            'beneficiary_id': self.beneficiary_id,
            'visit_date': self.visit_date.isoformat() if self.visit_date else None,
            'weight_kg': self.weight_kg,
            'height_cm': self.height_cm,
            'muac_cm': self.muac_cm,
            'nutrition_status': self.nutrition_status,
            'symptoms': self.symptoms,
            'treatment_given': self.treatment_given,
            'referral': self.referral,
            'referral_facility': self.referral_facility,
            'next_visit_date': self.next_visit_date.isoformat() if self.next_visit_date else None,
            'field_worker_id': self.field_worker_id,
            'notes': self.notes
        }


class FraudAlert(db.Model):
    __tablename__ = 'fraud_alerts'
    id = db.Column(db.Integer, primary_key=True)
    alert_type = db.Column(db.String(50))
    severity = db.Column(db.String(20))
    description = db.Column(db.Text)
    beneficiary_id = db.Column(db.Integer, db.ForeignKey('beneficiaries.id'), nullable=True)
    distribution_id = db.Column(db.Integer, db.ForeignKey('distributions.id'), nullable=True)
    status = db.Column(db.String(20), default='open')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    resolved_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    notes = db.Column(db.Text)

    def to_dict(self):
        return {
            'id': self.id,
            'alert_type': self.alert_type,
            'severity': self.severity,
            'description': self.description,
            'beneficiary_id': self.beneficiary_id,
            'distribution_id': self.distribution_id,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'notes': self.notes
        }


class SyncLog(db.Model):
    __tablename__ = 'sync_logs'
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(100))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    synced_at = db.Column(db.DateTime, default=datetime.utcnow)
    records_synced = db.Column(db.Integer, default=0)
    sync_type = db.Column(db.String(50))
    status = db.Column(db.String(20))
    error_log = db.Column(db.Text)

    def to_dict(self):
        return {
            'id': self.id,
            'device_id': self.device_id,
            'user_id': self.user_id,
            'synced_at': self.synced_at.isoformat() if self.synced_at else None,
            'records_synced': self.records_synced,
            'sync_type': self.sync_type,
            'status': self.status
        }
