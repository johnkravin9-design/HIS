from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Distribution, FraudAlert
from utils import log_action, role_required, resolve_beneficiary
import random, string

distributions_bp = Blueprint('distributions', __name__)

def gen_dist_id():
    return f"DIST-{''.join(random.choices(string.digits, k=7))}"

@distributions_bp.route('/', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_distributions():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    cycle = request.args.get('cycle', '')
    aid_type = request.args.get('aid_type', '')

    query = Distribution.query
    if cycle:
        query = query.filter_by(cycle=cycle)
    if aid_type:
        query = query.filter_by(aid_type=aid_type)

    paginated = query.order_by(Distribution.distribution_date.desc()).paginate(page=page, per_page=per_page)
    return jsonify({
        'distributions': [d.to_dict() for d in paginated.items],
        'total': paginated.total,
        'pages': paginated.pages,
        'current_page': page
    }), 200


@distributions_bp.route('/', methods=['POST'])
@jwt_required()
def create_distribution():
    current_user_id = get_jwt_identity()
    data = request.get_json()

    beneficiary = resolve_beneficiary(data.get('beneficiary_id'))
    if not beneficiary:
        return jsonify({'error': 'Beneficiary not found'}), 404
    if beneficiary.status != 'active':
        return jsonify({'error': f"Beneficiary is not active yet (status: {beneficiary.status}). Supervisor approval required before distribution."}), 403

    b_id = beneficiary.id
    cycle = data.get('cycle')
    aid_type = data.get('aid_type')

    existing = Distribution.query.filter_by(
        beneficiary_id=b_id, cycle=cycle, aid_type=aid_type
    ).first()

    if existing:
        alert = FraudAlert(
            alert_type='duplicate_distribution',
            severity='high',
            description=f"Beneficiary ID {b_id} received {aid_type} twice in cycle {cycle}.",
            beneficiary_id=b_id,
            status='open'
        )
        db.session.add(alert)
        db.session.commit()
        return jsonify({'error': f'Duplicate: beneficiary already received {aid_type} in {cycle}'}), 409

    dist = Distribution(
        distribution_id=gen_dist_id(),
        beneficiary_id=b_id,
        aid_type=aid_type,
        amount=data.get('amount'),
        quantity=data.get('quantity'),
        location=data.get('location'),
        latitude=data.get('latitude'),
        longitude=data.get('longitude'),
        distributed_by=int(current_user_id),
        cycle=cycle,
        notes=data.get('notes'),
        device_id=data.get('device_id')
    )
    db.session.add(dist)
    db.session.commit()

    log_action(int(current_user_id), 'distribute', 'distribution', dist.id, f"{aid_type} given to beneficiary {b_id} ({cycle})", new_value=f"amount={data.get('amount')}, qty={data.get('quantity')}", device_id=data.get('device_id'))

    open_alerts = FraudAlert.query.filter_by(beneficiary_id=b_id, status='open').count()
    if open_alerts > 0:
        cascade_alert = FraudAlert(
            alert_type='distribution_to_flagged_beneficiary',
            severity='medium',
            description=f"Distribution {dist.distribution_id} made to beneficiary {b_id}, who already has {open_alerts} open fraud alert(s).",
            beneficiary_id=b_id,
            distribution_id=dist.id,
            status='open'
        )
        db.session.add(cascade_alert)
        db.session.commit()

    return jsonify({'message': 'Distribution recorded', 'distribution': dist.to_dict()}), 201


@distributions_bp.route('/stats', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def distribution_stats():
    total = Distribution.query.count()
    by_type = db.session.query(
        Distribution.aid_type,
        db.func.count(Distribution.id),
        db.func.sum(Distribution.amount)
    ).group_by(Distribution.aid_type).all()

    by_cycle = db.session.query(
        Distribution.cycle,
        db.func.count(Distribution.id)
    ).group_by(Distribution.cycle).order_by(Distribution.cycle.desc()).limit(6).all()

    return jsonify({
        'total': total,
        'by_type': [{'type': t, 'count': c, 'total_amount': float(a or 0)} for t, c, a in by_type],
        'by_cycle': [{'cycle': cy, 'count': c} for cy, c in by_cycle]
    }), 200
