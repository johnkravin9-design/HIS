from functools import wraps
from flask import jsonify
from flask_jwt_extended import get_jwt_identity
from models import db, AuditLog, User, Beneficiary

def log_action(user_id, action, entity_type, entity_id=None, details=None, old_value=None, new_value=None, device_id=None):
    try:
        entry = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            old_value=old_value,
            new_value=new_value,
            device_id=device_id
        )
        db.session.add(entry)
        db.session.commit()
    except Exception as e:
        print(f"Audit log error: {e}")


def role_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = User.query.get(get_jwt_identity())
            if not user or user.role not in allowed_roles:
                return jsonify({'error': f"This action requires role: {' or '.join(allowed_roles)}"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def resolve_beneficiary(identifier):
    if identifier is None:
        return None
    s = str(identifier)
    ben = Beneficiary.query.filter_by(beneficiary_id=s).first()
    if ben:
        return ben
    if s.isdigit():
        return Beneficiary.query.get(int(s))
    return None
