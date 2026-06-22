from flask import Blueprint, jsonify, send_file
from flask_jwt_extended import jwt_required
from utils import role_required
from models import Beneficiary, Distribution, HealthVisit, FraudAlert
from datetime import datetime
import csv
import io

reports_bp = Blueprint('reports', __name__)

@reports_bp.route('/summary', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def summary():
    return jsonify({
        'total_beneficiaries': Beneficiary.query.count(),
        'active_beneficiaries': Beneficiary.query.filter_by(status='active').count(),
        'total_distributions': Distribution.query.count(),
        'total_health_visits': HealthVisit.query.count(),
        'open_fraud_alerts': FraudAlert.query.filter_by(status='open').count()
    }), 200


def make_csv(rows, fieldnames):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    mem = io.BytesIO(output.getvalue().encode('utf-8'))
    mem.seek(0)
    return mem


@reports_bp.route('/export/beneficiaries', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def export_beneficiaries():
    records = [b.to_dict() for b in Beneficiary.query.all()]
    if not records:
        return jsonify({'error': 'No beneficiary records to export'}), 404
    mem = make_csv(records, list(records[0].keys()))
    return send_file(mem,
        download_name=f'beneficiaries_{datetime.now().strftime("%Y%m%d")}.csv',
        as_attachment=True,
        mimetype='text/csv')


@reports_bp.route('/export/distributions', methods=['GET'])
@jwt_required()
@role_required('admin', 'supervisor')
def export_distributions():
    records = [d.to_dict() for d in Distribution.query.all()]
    if not records:
        return jsonify({'error': 'No distribution records to export'}), 404
    mem = make_csv(records, list(records[0].keys()))
    return send_file(mem,
        download_name=f'distributions_{datetime.now().strftime("%Y%m%d")}.csv',
        as_attachment=True,
        mimetype='text/csv')
