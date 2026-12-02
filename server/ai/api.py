from flask import Blueprint, current_app, jsonify, request
from werkzeug.exceptions import HTTPException
import authorization as auth
from simulation import runtime as rt
from . import service

blueprint = Blueprint('ai', __name__, url_prefix='/api/ai')

@blueprint.before_request
def authenticated():
    auth.require('business:view')

@blueprint.errorhandler(rt.BusinessError)
def business_error(error):
    return jsonify({'message': str(error)}), error.status

@blueprint.errorhandler(Exception)
def unexpected_error(error):
    if isinstance(error, HTTPException):
        return jsonify({'message': '智能分析请求失败，请检查接口地址和请求方式'}), error.code
    current_app.logger.exception('AI endpoint failed')
    return jsonify({'message': '智能分析服务处理异常，请稍后重新读取'}), 500

@blueprint.route('/reports/latest', methods=['GET'])
def latest():
    return jsonify(service.latest(request.args.get('scene'), request.args))

@blueprint.route('/reports/<ident>', methods=['GET'])
def report(ident):
    return jsonify(service.get_report(ident))

@blueprint.route('/reports', methods=['POST'])
def generate():
    if request.content_length and request.content_length > 4096:
        raise rt.BusinessError('分析请求过大', 413)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or type(data.get('force', False)) is not bool:
        raise rt.BusinessError('请提交有效的分析条件')
    for key in ['clusterId', 'runId']:
        if key in data and (not isinstance(data[key], str) or len(data[key]) > 100):
            raise rt.BusinessError('业务对象编号无效')
    result = service.create(data.get('scene'), data, data.get('force', False))
    return jsonify(result), 200 if result['status'] == 'completed' else 502
