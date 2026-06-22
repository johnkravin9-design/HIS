from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Beneficiary, FraudAlert, User
from utils import log_action, role_required
from datetime import datetime, date
from fuzzywuzzy import fuzz
import random, string

beneficiaries_bp = Blueprint('beneficiaries', __name__)

def generate_beneficiary_id():
    return f"HIS-{''.join(random.choices(string.digits, k=6))}"

def check_duplicates(first_name, last_name, dob, national_id=None, phone=None, exclude_id=None):
    duplicates = []
    for b in Beneficiary.query.all():
        if exclude_id and b.id == exclude_id:
            continue

        if national_id and b.national_id and b.national_id.strip() == national_id.strip():
            duplicates.append({
                'id': b.id, 'beneficiary_id': b.beneficiary_id,
                'full_name': f"{b.first_name} {b.last_name}",
                'match_score': 100, 'match_reason': 'Same National ID'
            })
            continue

        if phone and b.phone and b.phone.strip() == phone.strip():
            duplicates.append({
                'id': b.id, 'beneficiary_id': b.beneficiary_id,
                'full_name': f"{b.first_name} {b.last_name}",
                'match_score': 95, 'match_reason': 'Same phone number'
            })
            continue

        score = fuzz.token_sort_ratio(
            f"{first_name} {last_name}".lower(),
            f"{b.first_name} {b.last_name}".lower()
        )
        dob_match = dob and b.date_of_birth and str(dob) == str(b.date_of_birth)
        if score >= 85 or (score >= 70 and dob_match):
            duplicates.append({
                'id': b.id,
                'beneficiary_id': b.beneficiary_id,
                'full_name': f"{b.first_name} {b.last_name}",
                'date_of_birth': b.date_of_birth.isoformat() if b.date_of_birth else None,
                'match_score': score, 'match_reason': 'Similar name/DOB'
            })
    return duplicates


@beneficiaries_bp.route('/', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_beneficiaries():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '')
    program = request.args.get('program', '')
    status = request.args.get('status', '')

    query = Beneficiary.query
    if search:
        query = query.filter(db.or_(
            Beneficiary.first_name.ilike(f'%{search}%'),
            Beneficiary.last_name.ilike(f'%{search}%'),
            Beneficiary.beneficiary_id.ilike(f'%{search}%')
        ))
    if program:
        query = query.filter_by(program_type=program)
    if status:
        query = query.filter_by(status=status)

    paginated = query.order_by(Beneficiary.registered_at.desc()).paginate(page=page, per_page=per_page)
    return jsonify({
        'beneficiaries': [b.to_dict() for b in paginated.items],
        'total': paginated.total,
        'pages': paginated.pages,
        'current_page': page
    }), 200


@beneficiaries_bp.route('/<int:bid>', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_beneficiary(bid):
    b = Beneficiary.query.get_or_404(bid)
    data = b.to_dict()
    data['distributions'] = [d.to_dict() for d in b.distributions]
    data['health_visits'] = [h.to_dict() for h in b.health_visits]
    return jsonify(data), 200


@beneficiaries_bp.route('/<int:bid>/photo', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_photo(bid):
    b = Beneficiary.query.get_or_404(bid)
    if not b.photo_base64:
        return jsonify({'error': 'No photo available'}), 404
    return jsonify({'photo_base64': b.photo_base64}), 200


@beneficiaries_bp.route('/', methods=['POST'])
@jwt_required()
def create_beneficiary():
    current_user_id = get_jwt_identity()
    current_user = User.query.get(int(current_user_id))
    data = request.get_json()

    dob = None
    if data.get('date_of_birth'):
        try:
            dob = date.fromisoformat(data['date_of_birth'])
        except:
            pass

    duplicates = check_duplicates(
        data['first_name'], data['last_name'], dob,
        national_id=data.get('national_id'), phone=data.get('phone')
    )

    if duplicates and not data.get('force_create', False):
        return jsonify({
            'warning': 'Possible duplicates found',
            'duplicates': duplicates,
            'message': 'Send with force_create: true to proceed'
        }), 409

    if duplicates and data.get('force_create', False):
        for dup in duplicates:
            alert = FraudAlert(
                alert_type='duplicate_beneficiary',
                severity='high' if dup['match_score'] >= 95 else 'medium',
                description=f"'{data['first_name']} {data['last_name']}' matches {dup['beneficiary_id']} ({dup['match_reason']}, {dup['match_score']}% match). Force-created.",
                status='open'
            )
            db.session.add(alert)

    b = Beneficiary(
        beneficiary_id=generate_beneficiary_id(),
        first_name=data['first_name'],
        last_name=data['last_name'],
        date_of_birth=dob,
        gender=data.get('gender'),
        phone=data.get('phone'),
        national_id=data.get('national_id'),
        photo_base64=data.get('photo_base64'),
        address=data.get('address'),
        latitude=data.get('latitude'),
        longitude=data.get('longitude'),
        state=data.get('state'),
        lga=data.get('lga'),
        ward=data.get('ward'),
        household_size=data.get('household_size'),
        program_type=data.get('program_type'),
        status='active' if current_user and current_user.role in ['admin', 'supervisor'] else 'pending',
        registered_by=int(current_user_id),
        device_id=data.get('device_id')
    )
    db.session.add(b)
    db.session.commit()

    log_action(int(current_user_id), 'register', 'beneficiary', b.id, f"Registered {b.beneficiary_id} ({b.first_name} {b.last_name})", new_value=f"status={b.status}", device_id=data.get('device_id'))

    return jsonify({'message': 'Beneficiary registered', 'beneficiary': b.to_dict()}), 201


@beneficiaries_bp.route('/<int:bid>', methods=['PUT'])
@jwt_required()
@role_required('admin', 'supervisor')
def update_beneficiary(bid):
    b = Beneficiary.query.get_or_404(bid)
    data = request.get_json()
    changes_old = {}
    changes_new = {}
    for field in ['first_name','last_name','gender','phone','national_id','address',
                  'state','lga','ward','household_size','program_type','status']:
        if field in data and getattr(b, field) != data[field]:
            changes_old[field] = getattr(b, field)
            changes_new[field] = data[field]
            setattr(b, field, data[field])
    if data.get('photo_base64'):
        b.photo_base64 = data['photo_base64']
    if data.get('date_of_birth'):
        try:
            b.date_of_birth = date.fromisoformat(data['date_of_birth'])
        except:
            pass
    db.session.commit()
    if changes_old:
        log_action(int(get_jwt_identity()), 'update', 'beneficiary', b.id, f"Updated {b.beneficiary_id}", old_value=str(changes_old), new_value=str(changes_new))
    return jsonify({'message': 'Updated', 'beneficiary': b.to_dict()}), 200


@beneficiaries_bp.route('/stats', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_stats():
    total = Beneficiary.query.count()
    active = Beneficiary.query.filter_by(status='active').count()
    pending = Beneficiary.query.filter_by(status='pending').count()
    by_program = db.session.query(Beneficiary.program_type, db.func.count(Beneficiary.id)).group_by(Beneficiary.program_type).all()
    by_state = db.session.query(Beneficiary.state, db.func.count(Beneficiary.id)).group_by(Beneficiary.state).all()
    return jsonify({
        'total': total,
        'active': active,
        'pending': pending,
        'by_program': [{'program': p, 'count': c} for p, c in by_program],
        'by_state': [{'state': s, 'count': c} for s, c in by_state]
    }), 200


@beneficiaries_bp.route('/<int:bid>/approve', methods=['POST'])
@jwt_required()
@role_required('admin', 'supervisor')
def approve_beneficiary(bid):
    b = Beneficiary.query.get_or_404(bid)
    old_status = b.status
    b.status = 'active'
    db.session.commit()
    log_action(int(get_jwt_identity()), 'approve', 'beneficiary', b.id, f"Approved {b.beneficiary_id}", old_value=old_status, new_value='active')
    return jsonify({'message': 'Beneficiary approved', 'beneficiary': b.to_dict()}), 200


@beneficiaries_bp.route('/<int:bid>/reject', methods=['POST'])
@jwt_required()
@role_required('admin', 'supervisor')
def reject_beneficiary(bid):
    b = Beneficiary.query.get_or_404(bid)
    data = request.get_json() or {}
    old_status = b.status
    b.status = 'rejected'
    db.session.commit()
    log_action(int(get_jwt_identity()), 'reject', 'beneficiary', b.id, f"Rejected {b.beneficiary_id}: {data.get('reason', '')}", old_value=old_status, new_value='rejected')
    return jsonify({'message': 'Beneficiary rejected', 'beneficiary': b.to_dict()}), 200
