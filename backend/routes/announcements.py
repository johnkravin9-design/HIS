from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Announcement, User
from utils import role_required, log_action
from datetime import datetime

announcements_bp = Blueprint('announcements', __name__)

@announcements_bp.route('/', methods=['GET'])
@jwt_required()
def get_my_announcements():
    current_user = User.query.get(get_jwt_identity())
    now = datetime.utcnow()
    announcements = Announcement.query.filter(
        db.or_(Announcement.target_role == 'all', Announcement.target_role == current_user.role)
    ).filter(
        db.or_(Announcement.expires_at == None, Announcement.expires_at > now)
    ).order_by(Announcement.created_at.desc()).all()
    return jsonify({'announcements': [a.to_dict() for a in announcements]}), 200


@announcements_bp.route('/all', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def get_all_announcements():
    announcements = Announcement.query.order_by(Announcement.created_at.desc()).all()
    return jsonify({'announcements': [a.to_dict() for a in announcements]}), 200


@announcements_bp.route('/', methods=['POST'])
@jwt_required()
@role_required('admin')
def create_announcement():
    current_user_id = get_jwt_identity()
    data = request.get_json()

    expires_at = None
    if data.get('expires_at'):
        try:
            expires_at = datetime.fromisoformat(data['expires_at'])
        except:
            pass

    announcement = Announcement(
        title=data['title'],
        message=data['message'],
        target_role=data.get('target_role', 'all'),
        priority=data.get('priority', 'normal'),
        created_by=int(current_user_id),
        expires_at=expires_at
    )
    db.session.add(announcement)
    db.session.commit()

    log_action(int(current_user_id), 'create_announcement', 'announcement', announcement.id, f"Sent: '{announcement.title}' to {announcement.target_role}")

    return jsonify({'message': 'Announcement sent', 'announcement': announcement.to_dict()}), 201


@announcements_bp.route('/<int:aid>', methods=['DELETE'])
@jwt_required()
@role_required('admin')
def delete_announcement(aid):
    announcement = Announcement.query.get_or_404(aid)
    log_action(int(get_jwt_identity()), 'delete_announcement', 'announcement', announcement.id, f"Deleted: '{announcement.title}'")
    db.session.delete(announcement)
    db.session.commit()
    return jsonify({'message': 'Announcement deleted'}), 200
