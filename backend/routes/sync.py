from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Beneficiary, Distribution, HealthVisit, SyncLog, User, Incident
from utils import resolve_beneficiary, log_action
from datetime import date
import random, string

sync_bp = Blueprint('sync', __name__)

def gen_id(prefix, n=6):
    return f"{prefix}-{''.join(random.choices(string.digits, k=n))}"

@sync_bp.route('/push', methods=['POST'])
@jwt_required()
def push_sync():
    current_user_id = get_jwt_identity()
    current_user = User.query.get(int(current_user_id))
    new_beneficiary_status = 'active' if current_user and current_user.role in ['admin', 'supervisor'] else 'pending'
    data = request.get_json()
    device_id = data.get('device_id', 'unknown')
    records_synced = 0
    errors = []
    synced_items = []

    for item in data.get('beneficiaries', []):
        try:
            if not Beneficiary.query.filter_by(beneficiary_id=item.get('beneficiary_id')).first():
                dob = None
                if item.get('date_of_birth'):
                    try:
                        dob = date.fromisoformat(item['date_of_birth'])
                    except:
                        pass
                b = Beneficiary(
                    beneficiary_id=item.get('beneficiary_id') or gen_id('HIS'),
                    first_name=item['first_name'],
                    last_name=item['last_name'],
                    date_of_birth=dob,
                    gender=item.get('gender'),
                    phone=item.get('phone'),
                    national_id=item.get('national_id'),
                    photo_base64=item.get('photo_base64'),
                    address=item.get('address'),
                    latitude=item.get('latitude'),
                    longitude=item.get('longitude'),
                    state=item.get('state'),
                    lga=item.get('lga'),
                    ward=item.get('ward'),
                    household_size=item.get('household_size'),
                    program_type=item.get('program_type'),
                    status=new_beneficiary_status,
                    registered_by=int(current_user_id),
                    device_id=device_id
                )
                db.session.add(b)
                records_synced += 1
                synced_items.append(('register', 'beneficiary', b, f"Synced registration {b.beneficiary_id}"))
        except Exception as e:
            errors.append(f"Beneficiary: {str(e)}")

    for item in data.get('distributions', []):
        try:
            if not Distribution.query.filter_by(distribution_id=item.get('distribution_id')).first():
                beneficiary = resolve_beneficiary(item.get('beneficiary_id'))
                if not beneficiary:
                    errors.append(f"Distribution skipped: beneficiary {item.get('beneficiary_id')} not found")
                    continue
                if beneficiary.status != 'active':
                    errors.append(f"Distribution skipped: beneficiary {beneficiary.beneficiary_id} not yet approved (status: {beneficiary.status})")
                    continue
                dist = Distribution(
                    distribution_id=item.get('distribution_id') or gen_id('DIST', 7),
                    beneficiary_id=beneficiary.id,
                    aid_type=item.get('aid_type'),
                    amount=item.get('amount'),
                    quantity=item.get('quantity'),
                    location=item.get('location'),
                    latitude=item.get('latitude'),
                    longitude=item.get('longitude'),
                    distributed_by=int(current_user_id),
                    cycle=item.get('cycle'),
                    notes=item.get('notes'),
                    device_id=device_id
                )
                db.session.add(dist)
                records_synced += 1
                synced_items.append(('distribute', 'distribution', dist, f"Synced distribution to {beneficiary.beneficiary_id}"))
        except Exception as e:
            errors.append(f"Distribution: {str(e)}")

    for item in data.get('health_visits', []):
        try:
            if not HealthVisit.query.filter_by(visit_id=item.get('visit_id')).first():
                hv_beneficiary = resolve_beneficiary(item.get('beneficiary_id'))
                if not hv_beneficiary:
                    errors.append(f"Health visit skipped: beneficiary {item.get('beneficiary_id')} not found")
                    continue
                if hv_beneficiary.status != 'active':
                    errors.append(f"Health visit skipped: beneficiary {hv_beneficiary.beneficiary_id} not yet approved (status: {hv_beneficiary.status})")
                    continue
                next_visit = None
                if item.get('next_visit_date'):
                    try:
                        next_visit = date.fromisoformat(item['next_visit_date'])
                    except:
                        pass
                v = HealthVisit(
                    visit_id=item.get('visit_id') or gen_id('VIS'),
                    beneficiary_id=hv_beneficiary.id,
                    weight_kg=item.get('weight_kg'),
                    height_cm=item.get('height_cm'),
                    muac_cm=item.get('muac_cm'),
                    nutrition_status=item.get('nutrition_status', 'Unknown'),
                    symptoms=item.get('symptoms'),
                    treatment_given=item.get('treatment_given'),
                    referral=item.get('referral', False),
                    referral_facility=item.get('referral_facility'),
                    next_visit_date=next_visit,
                    field_worker_id=int(current_user_id),
                    notes=item.get('notes'),
                    device_id=device_id
                )
                db.session.add(v)
                records_synced += 1
                synced_items.append(('health_visit', 'health_visit', v, f"Synced health visit for {hv_beneficiary.beneficiary_id}"))
        except Exception as e:
            errors.append(f"Health: {str(e)}")

    for item in data.get('incidents', []):
        try:
            if not Incident.query.filter_by(incident_id=item.get('incident_id')).first():
                inc = Incident(
                    incident_id=item.get('incident_id') or gen_id('INC'),
                    category=item.get('category'),
                    priority=item.get('priority', 'medium'),
                    description=item.get('description'),
                    photo_base64=item.get('photo_base64'),
                    latitude=item.get('latitude'),
                    longitude=item.get('longitude'),
                    location_name=item.get('location_name'),
                    reported_by=int(current_user_id),
                    device_id=device_id
                )
                db.session.add(inc)
                records_synced += 1
                synced_items.append(('report_incident', 'incident', inc, f"Synced incident report ({inc.category}, {inc.priority})"))
        except Exception as e:
            errors.append(f"Incident: {str(e)}")

    log = SyncLog(
        device_id=device_id,
        user_id=int(current_user_id),
        records_synced=records_synced,
        sync_type='push',
        status='success' if not errors else 'partial',
        error_log='\n'.join(errors) if errors else None
    )
    db.session.add(log)
    db.session.commit()

    for action, entity_type, obj, details in synced_items:
        log_action(int(current_user_id), action, entity_type, obj.id, details, device_id=device_id)

    return jsonify({
        'message': 'Sync complete',
        'records_synced': records_synced,
        'errors': errors
    }), 200


@sync_bp.route('/pull', methods=['GET'])
@jwt_required()
def pull_sync():
    beneficiaries = Beneficiary.query.filter_by(status='active').limit(500).all()
    return jsonify({
        'beneficiaries': [b.to_dict() for b in beneficiaries]
    }), 200
