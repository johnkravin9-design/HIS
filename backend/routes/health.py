from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, HealthVisit
from utils import role_required, resolve_beneficiary, log_action
from datetime import date
import random, string

health_bp = Blueprint('health', __name__)

def gen_visit_id():
    return f"VIS-{''.join(random.choices(string.digits, k=6))}"

def classify_nutrition(muac):
    if muac is None:
        return 'Unknown'
    if muac < 11.5:
        return 'SAM'
    elif muac < 12.5:
        return 'MAM'
    return 'Normal'


@health_bp.route('/', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_visits():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('nutrition_status', '')
    b_id = request.args.get('beneficiary_id', '')

    query = HealthVisit.query
    if status:
        query = query.filter_by(nutrition_status=status)
    if b_id:
        query = query.filter_by(beneficiary_id=int(b_id))

    paginated = query.order_by(HealthVisit.visit_date.desc()).paginate(page=page, per_page=per_page)
    return jsonify({
        'visits': [v.to_dict() for v in paginated.items],
        'total': paginated.total,
        'pages': paginated.pages
    }), 200


@health_bp.route('/', methods=['POST'])
@jwt_required()
def create_visit():
    current_user_id = get_jwt_identity()
    data = request.get_json()

    beneficiary = resolve_beneficiary(data.get('beneficiary_id'))
    if not beneficiary:
        return jsonify({'error': 'Beneficiary not found'}), 404
    if beneficiary.status != 'active':
        return jsonify({'error': f"Beneficiary is not active yet (status: {beneficiary.status}). Supervisor approval required before health visit."}), 403

    muac = data.get('muac_cm')
    nutrition_status = data.get('nutrition_status') or classify_nutrition(muac)

    next_visit = None
    if data.get('next_visit_date'):
        try:
            next_visit = date.fromisoformat(data['next_visit_date'])
        except:
            pass

    visit = HealthVisit(
        visit_id=gen_visit_id(),
        beneficiary_id=beneficiary.id,
        weight_kg=data.get('weight_kg'),
        height_cm=data.get('height_cm'),
        muac_cm=muac,
        nutrition_status=nutrition_status,
        symptoms=data.get('symptoms'),
        treatment_given=data.get('treatment_given'),
        referral=data.get('referral', False),
        referral_facility=data.get('referral_facility'),
        next_visit_date=next_visit,
        field_worker_id=int(current_user_id),
        notes=data.get('notes'),
        device_id=data.get('device_id')
    )
    db.session.add(visit)
    db.session.commit()

    log_action(int(current_user_id), 'health_visit', 'health_visit', visit.id, f"Visit for beneficiary {beneficiary.beneficiary_id}: {nutrition_status}", device_id=data.get('device_id'))

    return jsonify({
        'message': 'Health visit recorded',
        'visit': visit.to_dict(),
        'nutrition_status': nutrition_status
    }), 201


@health_bp.route('/stats', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def health_stats():
    return jsonify({
        'total_visits': HealthVisit.query.count(),
        'SAM': HealthVisit.query.filter_by(nutrition_status='SAM').count(),
        'MAM': HealthVisit.query.filter_by(nutrition_status='MAM').count(),
        'Normal': HealthVisit.query.filter_by(nutrition_status='Normal').count(),
        'referrals': HealthVisit.query.filter_by(referral=True).count()
    }), 200
