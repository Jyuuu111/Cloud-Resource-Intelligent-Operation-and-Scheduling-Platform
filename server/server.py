"""CloudScope local development API: resource operations with synthetic data."""
import os
from flask import Flask,jsonify,request,send_from_directory,abort
from pathlib import Path
from werkzeug.exceptions import HTTPException
from simulation import runtime as rt
from simulation.api import blueprint as demo_api
from simulation.platform_api import blueprint as platform_api
import authorization
from admin_api import blueprint as admin_api,after_response
from ai.api import blueprint as ai_api
from scale_api import blueprint as scale_api
from view_api import blueprint as view_api

app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=16*1024*1024
for blueprint in [demo_api,platform_api,authorization.bp,admin_api,ai_api,scale_api,view_api]:app.register_blueprint(blueprint)
app.before_request(authorization.enforce)
app.after_request(after_response)

@app.errorhandler(rt.BusinessError)
def business_error(error):return jsonify({'message':str(error),'code':error.status}),error.status

@app.errorhandler(HTTPException)
def http_error(error):return jsonify({'message':error.name,'code':error.code}),error.code

@app.errorhandler(Exception)
def unexpected_error(error):
    app.logger.exception('Request failed')
    return jsonify({'message':'服务暂不可用，请稍后重试','code':500}),500

@app.route('/api/health')
def health():return jsonify({'name':'CloudScope','status':'ok','syntheticData':True})

@app.get('/')
@app.get('/<path:asset>')
def frontend(asset='index.html'):
    if asset=='api' or asset.startswith('api/'):abort(404)
    directory=Path(__file__).resolve().parents[1]/'dist'
    if not (directory/'index.html').is_file():raise rt.BusinessError('请先执行 npm run build，或使用 npm run serve 开发前端',503)
    return send_from_directory(directory,asset)

if __name__=='__main__':
    app.run(host=os.getenv('CLOUDSCOPE_HOST','127.0.0.1'),port=int(os.getenv('CLOUDSCOPE_PORT','5100')),debug=False)
