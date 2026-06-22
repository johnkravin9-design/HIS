import os
from flask import Flask, send_from_directory
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from config import Config
from models import db, User
from werkzeug.security import generate_password_hash
from routes.auth import auth_bp
from routes.beneficiaries import beneficiaries_bp
from routes.distributions import distributions_bp
from routes.health import health_bp
from routes.sync import sync_bp
from routes.fraud import fraud_bp
from routes.reports import reports_bp
from routes.audit import audit_bp
from routes.incidents import incidents_bp
from routes.tasks import tasks_bp
from routes.announcements import announcements_bp

DASHBOARD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'dashboard'))
MOBILE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'mobile'))

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    JWTManager(app)
    CORS(app)

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(beneficiaries_bp, url_prefix='/api/beneficiaries')
    app.register_blueprint(distributions_bp, url_prefix='/api/distributions')
    app.register_blueprint(health_bp, url_prefix='/api/health')
    app.register_blueprint(sync_bp, url_prefix='/api/sync')
    app.register_blueprint(fraud_bp, url_prefix='/api/fraud')
    app.register_blueprint(reports_bp, url_prefix='/api/reports')
    app.register_blueprint(audit_bp, url_prefix='/api/audit')
    app.register_blueprint(incidents_bp, url_prefix='/api/incidents')
    app.register_blueprint(tasks_bp, url_prefix='/api/tasks')
    app.register_blueprint(announcements_bp, url_prefix='/api/announcements')

    @app.route('/')
    def serve_login():
        return send_from_directory(DASHBOARD_DIR, 'login.html')

    @app.route('/<path:filename>')
    def serve_dashboard_files(filename):
        return send_from_directory(DASHBOARD_DIR, filename)

    @app.route('/field/')
    def serve_field_app():
        return send_from_directory(MOBILE_DIR, 'index.html')

    @app.route('/field/<path:filename>')
    def serve_field_files(filename):
        return send_from_directory(MOBILE_DIR, filename)

    with app.app_context():
        db.create_all()
        seed_admin()

    return app

def seed_admin():
    if not User.query.filter_by(username='admin').first():
        admin = User(
            username='admin',
            email='admin@his.org',
            password_hash=generate_password_hash('Admin@2024'),
            role='admin',
            full_name='System Administrator',
            is_active=True
        )
        db.session.add(admin)
        db.session.commit()
        print("✅ Admin created — username: admin | password: Admin@2024")

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)
