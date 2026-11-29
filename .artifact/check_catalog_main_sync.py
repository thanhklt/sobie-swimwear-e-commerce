"""Integration self-check: main startup, template namespace, role cookies and Origin."""
from pathlib import Path
import json
import subprocess
import sys
from types import SimpleNamespace
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app
from app.config.settings import Config
from app.database.engine import engine,session_factory
from app.modules.catalog.service import get_cart_variants
from app.modules.identity.facade import AuthenticatedSession,Role

keys=json.loads(subprocess.check_output(['docker','exec','sobie-catalog-main-demo-db','psql','-U','postgres','-d','catalog_demo','-At','-c',"SELECT json_build_object('product',product_key,'category',product_category_key) FROM catalog.product ORDER BY product_id LIMIT 1"],text=True))
original_identity=app.state.identity
original_demo=Config.CATALOG_DEMO
class Sessions:
    async def authenticate_session(self,token,portal):
        roles={'employee-fixture':Role.EMPLOYEE,'admin-fixture':Role.ADMIN,'customer-fixture':Role.CUSTOMER}
        role=roles.get(token)
        if role is None:return None
        return AuthenticatedSession(uuid4(),uuid4(),role)

async def cart_contract():
    from app.modules.catalog.repository import rows
    async with session_factory() as db:
        key=(await rows(db,'SELECT variant_key FROM catalog.variant LIMIT 1'))[0]['variant_key']
        result=await get_cart_variants(db,[key])
        assert key in result and result[key].variant_id and isinstance(result[key].sellable,bool)

try:
    Config.CATALOG_DEMO=False
    with TestClient(app,base_url='https://testserver') as client:
        assert client.get('/').json()['message']
        assert client.get('/',headers={'Accept':'text/html'}).status_code==200
        assert client.get('/api/v1/identity/login').status_code==200
        assert client.get('/api/v1/identity/portal/login').status_code==200
        response=client.get('/api/v1/catalog/staff/products',follow_redirects=False)
        assert response.status_code==303 and '/identity/portal/login' in response.headers['location']
        app.state.identity=SimpleNamespace(sessions=Sessions())
        client.cookies.set('storefront_session','customer-fixture')
        assert client.get('/api/v1/catalog/staff/products',follow_redirects=False).status_code==303
        client.cookies.set('portal_session','admin-fixture')
        assert client.get('/api/v1/catalog/staff/products',follow_redirects=False).status_code==403
        client.cookies.set('portal_session','employee-fixture')
        assert client.get('/api/v1/catalog/staff/products').status_code==200
        target='/api/v1/catalog/staff/products/'+keys['product']+'/status'
        assert client.post(target,data={'status':'INACTIVE'}).status_code==403
        assert client.post(target,data={'status':'INACTIVE'},headers={'Origin':'https://evil.example'}).status_code==403
        assert client.post(target,data={'status':'INACTIVE'},headers={'Origin':'https://testserver'}).status_code==503
        assert client.get('/api/v1/catalog/products/'+keys['product']).status_code==200
        assert client.get('/api/v1/catalog/categories/'+keys['category']+'/products?sort=name_desc&min_price=0').status_code==200
        assert client.get('/api/v1/catalog/staff/taxonomy/sizes').status_code==200
        assert client.get('/api/v1/catalog/staff/taxonomy/colors').status_code==404
        client.portal.call(cart_contract)
        client.portal.call(engine.dispose)
    print('Main integration, size-only catalog, cart facade, role cookies and Origin checks passed')
finally:
    app.state.identity=original_identity
    Config.CATALOG_DEMO=original_demo
