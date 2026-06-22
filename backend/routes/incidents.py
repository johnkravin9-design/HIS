from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Incident
from utils import role_required, log_action
from datetime import datetime
import random, string

incidents_bp = Blueprint('incidents', __name__)

def gen_incident_id():
    return f"INC-{''.join(random.choices(string.digits, k=6))}"

@incidents_bp.route('/', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_incidents():
    status = request.args.get('status', '')
    priority = request.args.get('priority', '')
    category = request.args.get('category', '')

    query = Incident.query
    if status:
        query = query.filter_by(status=status)
    if priority:
        query = query.filter_by(priority=priority)
    if category:
        query = query.filter_by(category=category)

    incidents = query.order_by(Incident.reported_at.desc()).all()
    return jsonify({'incidents': [i.to_dict() for i in incidents], 'total': len(incidents)}), 200


@incidents_bp.route('/<int:iid>/photo', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_incident_photo(iid):
    incident = Incident.query.get_or_404(iid)
    if not incident.photo_base64:
        return jsonify({'error': 'No photo available'}), 404
    return jsonify({'photo_base64': incident.photo_base64}), 200


@incidents_bp.route('/', methods=['POST'])
@jwt_required()
def create_incident():
    current_user_id = get_jwt_identity()
    data = request.get_json()

    incident = Incident(
        incident_id=gen_incident_id(),
        category=data.get('category'),
        priority=data.get('priority', 'medium'),
        description=data.get('description'),
        photo_base64=data.get('photo_base64'),
        latitude=data.get('latitude'),
        longitude=data.get('longitude'),
        location_name=data.get('location_name'),
        reported_by=int(current_user_id),
        device_id=data.get('device_id')
    )
    db.session.add(incident)
    db.session.commit()

    log_action(int(current_user_id), 'report_incident', 'incident', incident.id,
               f"Reported {incident.category} incident ({incident.priority})",
               new_value="status=open", device_id=data.get('device_id'))

    return jsonify({'message': 'Incident reported', 'incident': incident.to_dict()}), 201


@incidents_bp.route('/<int:iid>/resolve', methods=['POST'])
@jwt_required()
@role_required('admin', 'supervisor')
def resolve_incident(iid):
    incident = Incident.query.get_or_404(iid)
    data = request.get_json() or {}
    old_status = incident.status
    incident.status = data.get('status', 'resolved')
    incident.resolved_at = datetime.utcnow()
    incident.resolved_by = int(get_jwt_identity())
    incident.resolution_notes = data.get('notes', '')
    db.session.commit()

    log_action(int(get_jwt_identity()), 'resolve_incident', 'incident', incident.id,
               f"Incident {incident.incident_id} marked {incident.status}",
               old_value=old_status, new_value=incident.status)

    return jsonify({'message': 'Incident updated', 'incident': incident.to_dict()}), 200


@incidents_bp.route('/stats', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def incident_stats():
    return jsonify({
        'total': Incident.query.count(),
        'open': Incident.query.filter_by(status='open').count(),
        'critical': Incident.query.filter_by(priority='critical', status='open').count(),
        'high': Incident.query.filter_by(priority='high', status='open').count()
    }), 200
