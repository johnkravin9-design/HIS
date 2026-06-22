from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User
from datetime import datetime
from utils import log_action

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400

    user = User.query.filter_by(username=username, is_active=True).first()

    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'error': 'Invalid credentials'}), 401

    user.last_login = datetime.utcnow()
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    return jsonify({'access_token': token, 'user': user.to_dict()}), 200


@auth_bp.route('/register', methods=['POST'])
@jwt_required()
def register_user():
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)

    if current_user.role != 'admin':
        return jsonify({'error': 'Only admins can create new users'}), 403

    data = request.get_json()

    if User.query.filter_by(username=data.get('username')).first():
        return jsonify({'error': 'Username already exists'}), 400

    if User.query.filter_by(email=data.get('email')).first():
        return jsonify({'error': 'Email already exists'}), 400

    new_user = User(
        username=data['username'],
        email=data['email'],
        password_hash=generate_password_hash(data['password']),
        role=data.get('role', 'field_worker'),
        full_name=data['full_name'],
        phone=data.get('phone'),
        location=data.get('location')
    )
    db.session.add(new_user)
    db.session.commit()

    log_action(int(current_user_id), 'create_user', 'user', new_user.id, f"Created user {new_user.username}", new_value=f"role={new_user.role}, location={new_user.location}")

    return jsonify({'message': 'User created', 'user': new_user.to_dict()}), 201


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_me():
    user = User.query.get(get_jwt_identity())
    if not user:
        return jsonify({'error': 'Not found'}), 404
    return jsonify(user.to_dict()), 200


@auth_bp.route('/users', methods=['GET'])
@jwt_required()
def get_users():
    current_user = User.query.get(get_jwt_identity())
    if current_user.role not in ['admin', 'supervisor']:
        return jsonify({'error': 'Unauthorized'}), 403
    return jsonify([u.to_dict() for u in User.query.all()]), 200


@auth_bp.route('/users/<int:user_id>', methods=['PUT'])
@jwt_required()
def update_user(user_id):
    current_user = User.query.get(get_jwt_identity())
    if current_user.role != 'admin':
        return jsonify({'error': 'Only admins can update users'}), 403

    user = User.query.get_or_404(user_id)
    data = request.get_json()

    old_summary = f"role={user.role}, location={user.location}, active={user.is_active}"

    if 'role' in data:
        user.role = data['role']
    if 'location' in data:
        user.location = data['location']
    if 'is_active' in data:
        user.is_active = data['is_active']
    if 'full_name' in data:
        user.full_name = data['full_name']
    if 'phone' in data:
        user.phone = data['phone']

    db.session.commit()

    new_summary = f"role={user.role}, location={user.location}, active={user.is_active}"
    log_action(int(get_jwt_identity()), 'update_user', 'user', user.id, f"Updated user {user.username}", old_value=old_summary, new_value=new_summary)

    return jsonify({'message': 'User updated', 'user': user.to_dict()}), 200


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    user = User.query.get(get_jwt_identity())
    data = request.get_json()

    if not check_password_hash(user.password_hash, data.get('old_password')):
        return jsonify({'error': 'Old password incorrect'}), 400

    user.password_hash = generate_password_hash(data['new_password'])
    db.session.commit()
    return jsonify({'message': 'Password updated'}), 200
