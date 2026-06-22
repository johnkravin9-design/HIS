from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Task, User
from utils import role_required, log_action
from datetime import datetime, date

tasks_bp = Blueprint('tasks', __name__)

@tasks_bp.route('/', methods=['GET'])
@jwt_required()
def get_tasks():
    current_user = User.query.get(get_jwt_identity())
    status = request.args.get('status', '')
    assigned_to = request.args.get('assigned_to', '')

    query = Task.query
    if current_user.role == 'field_worker':
        query = query.filter_by(assigned_to=current_user.id)
    elif assigned_to:
        query = query.filter_by(assigned_to=int(assigned_to))

    if status:
        query = query.filter_by(status=status)

    tasks = query.order_by(Task.created_at.desc()).all()
    return jsonify({'tasks': [t.to_dict() for t in tasks], 'total': len(tasks)}), 200


@tasks_bp.route('/', methods=['POST'])
@jwt_required()
@role_required('admin', 'supervisor')
def create_task():
    current_user_id = get_jwt_identity()
    data = request.get_json()

    due_date = None
    if data.get('due_date'):
        try:
            due_date = date.fromisoformat(data['due_date'])
        except:
            pass

    task = Task(
        title=data['title'],
        description=data.get('description'),
        assigned_to=data['assigned_to'],
        assigned_by=int(current_user_id),
        due_date=due_date,
        priority=data.get('priority', 'medium')
    )
    db.session.add(task)
    db.session.commit()

    log_action(int(current_user_id), 'assign_task', 'task', task.id, f"Assigned task '{task.title}' to user {task.assigned_to}")

    return jsonify({'message': 'Task assigned', 'task': task.to_dict()}), 201


@tasks_bp.route('/<int:tid>/status', methods=['PUT'])
@jwt_required()
def update_task_status(tid):
    current_user = User.query.get(get_jwt_identity())
    task = Task.query.get_or_404(tid)

    if current_user.role == 'field_worker' and task.assigned_to != current_user.id:
        return jsonify({'error': 'You can only update your own tasks'}), 403

    data = request.get_json()
    old_status = task.status
    task.status = data.get('status', task.status)
    if data.get('notes'):
        task.notes = data['notes']
    if task.status == 'completed':
        task.completed_at = datetime.utcnow()

    db.session.commit()

    log_action(int(get_jwt_identity()), 'update_task', 'task', task.id, f"Task '{task.title}' status changed", old_value=old_status, new_value=task.status)

    return jsonify({'message': 'Task updated', 'task': task.to_dict()}), 200


@tasks_bp.route('/stats', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def task_stats():
    return jsonify({
        'total': Task.query.count(),
        'pending': Task.query.filter_by(status='pending').count(),
        'in_progress': Task.query.filter_by(status='in_progress').count(),
        'completed': Task.query.filter_by(status='completed').count()
    }), 200
