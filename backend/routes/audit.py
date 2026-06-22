from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import AuditLog, User

audit_bp = Blueprint('audit', __name__)

@audit_bp.route('/', methods=['GET'])
@jwt_required()
def get_audit_logs():
    current_user = User.query.get(get_jwt_identity())
    if current_user.role not in ['admin', 'supervisor']:
        return jsonify({'error': 'Unauthorized'}), 403

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 30, type=int)
    paginated = AuditLog.query.order_by(AuditLog.timestamp.desc()).paginate(page=page, per_page=per_page)
    return jsonify({
        'logs': [l.to_dict() for l in paginated.items],
        'total': paginated.total,
        'pages': paginated.pages
    }), 200
