from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, FraudAlert, User, Beneficiary, Distribution
from utils import role_required
from datetime import datetime

fraud_bp = Blueprint('fraud', __name__)

@fraud_bp.route('/', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_alerts():
    status = request.args.get('status', '')
    severity = request.args.get('severity', '')
    query = FraudAlert.query
    if status:
        query = query.filter_by(status=status)
    if severity:
        query = query.filter_by(severity=severity)
    alerts = query.order_by(FraudAlert.created_at.desc()).all()
    return jsonify({'alerts': [a.to_dict() for a in alerts], 'total': len(alerts)}), 200


@fraud_bp.route('/<int:alert_id>/resolve', methods=['POST'])
@jwt_required()
@role_required('admin', 'supervisor')
def resolve_alert(alert_id):
    current_user_id = get_jwt_identity()
    alert = FraudAlert.query.get_or_404(alert_id)
    data = request.get_json()
    alert.status = data.get('status', 'resolved')
    alert.resolved_at = datetime.utcnow()
    alert.resolved_by = int(current_user_id)
    alert.notes = data.get('notes', '')
    db.session.commit()
    return jsonify({'message': 'Alert updated', 'alert': alert.to_dict()}), 200


@fraud_bp.route('/stats', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def fraud_stats():
    return jsonify({
        'total': FraudAlert.query.count(),
        'open': FraudAlert.query.filter_by(status='open').count(),
        'high_severity': FraudAlert.query.filter_by(severity='high', status='open').count(),
        'medium_severity': FraudAlert.query.filter_by(severity='medium', status='open').count()
    }), 200


@fraud_bp.route('/worker-stats', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def worker_stats():
    workers = User.query.filter(User.role.in_(['field_worker', 'supervisor'])).all()
    stats = []
    for w in workers:
        total_beneficiaries = Beneficiary.query.filter_by(registered_by=w.id).count()
        total_distributions = Distribution.query.filter_by(distributed_by=w.id).count()
        ben_ids = [b.id for b in Beneficiary.query.filter_by(registered_by=w.id).all()]
        flags = FraudAlert.query.filter(FraudAlert.beneficiary_id.in_(ben_ids)).count() if ben_ids else 0
        total_records = total_beneficiaries + total_distributions
        flag_rate = round((flags / total_records) * 100, 1) if total_records else 0
        stats.append({
            'worker_id': w.id,
            'full_name': w.full_name,
            'role': w.role,
            'beneficiaries_registered': total_beneficiaries,
            'distributions_made': total_distributions,
            'flags': flags,
            'flag_rate_percent': flag_rate
        })
    stats.sort(key=lambda x: x['flag_rate_percent'], reverse=True)
    return jsonify({'workers': stats}), 200
