"""Pruebas contra la API real y su PostgreSQL, sin usar una base en memoria."""
import json,os,secrets,time,unittest,urllib.request,urllib.error
BASE=os.environ.get('TEST_API_URL','http://127.0.0.1:8088')

def request(method,path,data=None,raw=None,content_type='application/json'):
    body=json.dumps(data).encode('utf-8') if data is not None else raw
    req=urllib.request.Request(BASE+path,data=body,method=method,headers={'Content-Type':content_type})
    try:response=urllib.request.urlopen(req,timeout=10)
    except urllib.error.HTTPError as error:response=error
    with response:
        text=response.read().decode('utf-8')
        return response.status,json.loads(text) if text else None,dict(response.headers)

class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for attempt in range(30):
            try:
                if request('GET','/api/health')[0]==200:return
            except Exception:
                pass
            time.sleep(1)
        raise RuntimeError('La API no estuvo lista para ejecutar las pruebas.')
    def setUp(self):self.created=[]
    def tearDown(self):
        for product_id in self.created:request('DELETE','/api/productos/'+str(product_id))
    def valid(self,**changes):
        data={'codigo':'QA-'+secrets.token_hex(5).upper(),'nombre':'Producto temporal de prueba','precio':'12.35','stock':7,'descripcion':'Registro ficticio para pruebas automatizadas.'}
        data.update(changes);return data
    def create(self,**changes):
        payload=self.valid(**changes);code,data,headers=request('POST','/api/productos',payload)
        self.assertEqual(code,201,data);self.created.append(data['id']);return data,headers
    def test_01_health_real_postgresql(self):
        code,data,_=request('GET','/api/health');self.assertEqual(code,200);self.assertEqual(data,{'ok':True,'database':'postgresql'})
    def test_02_crud_complete_and_decimal(self):
        product,headers=self.create();path='/api/productos/'+str(product['id'])
        self.assertEqual(headers.get('Location'),path)
        code,data,_=request('GET',path);self.assertEqual(code,200);self.assertEqual(data['precio'],'12.35')
        payload=self.valid(codigo=product['codigo'],nombre='Producto actualizado',precio='9.90',stock=0)
        code,data,_=request('PUT',path,payload);self.assertEqual(code,200);self.assertEqual(data['stock'],0)
        code,data,_=request('GET',path);self.assertEqual(data['nombre'],'Producto actualizado');self.assertEqual(data['precio'],'9.90')
        code,data,_=request('DELETE',path);self.assertEqual(code,204);self.assertIsNone(data)
        code,_,_=request('GET',path);self.assertEqual(code,404)
    def test_03_search_and_missing_record(self):
        product,_=self.create();code,data,_=request('GET','/api/productos?q='+product['codigo']);self.assertEqual(code,200);self.assertEqual(data['total'],1)
        self.assertEqual(request('GET','/api/productos/2147483647')[0],404)
        self.assertEqual(request('DELETE','/api/productos/2147483647')[0],404)
    def test_04_duplicate_rollback(self):
        product,_=self.create();code,_,_=request('POST','/api/productos',self.valid(codigo=product['codigo']));self.assertEqual(code,409)
        self.assertEqual(request('GET','/api/health')[0],200)
    def test_05_negative_values_and_boolean_stock(self):
        for changes in [{'precio':'-1'},{'stock':-1},{'stock':True},{'stock':2.5}]:
            with self.subTest(changes=changes):self.assertEqual(request('POST','/api/productos',self.valid(**changes))[0],400)
    def test_06_price_precision_and_invalid_numbers(self):
        for value in ['1.999','NaN','Infinity',True,'100000000.00']:
            with self.subTest(price=value):self.assertEqual(request('POST','/api/productos',self.valid(precio=value))[0],400)
    def test_07_required_fields_and_unknown_fields(self):
        for key in ['codigo','nombre','precio','stock']:
            payload=self.valid();payload.pop(key);self.assertEqual(request('POST','/api/productos',payload)[0],400)
        self.assertEqual(request('POST','/api/productos',self.valid(id=42))[0],400)
    def test_08_json_and_content_type(self):
        self.assertEqual(request('POST','/api/productos',raw=b'{bad-json')[0],400)
        self.assertEqual(request('POST','/api/productos',raw=b'codigo=ABC',content_type='text/plain')[0],415)
        self.assertEqual(request('POST','/api/productos',data=[])[0],400)
    def test_09_limits_and_normalized_code(self):
        product,_=self.create(codigo=' qA-'+secrets.token_hex(4)+' ');self.assertEqual(product['codigo'],product['codigo'].strip().upper())
        self.assertEqual(request('POST','/api/productos',self.valid(nombre='x'))[0],400)
        self.assertEqual(request('POST','/api/productos',self.valid(descripcion='x'*501))[0],400)
    def test_10_safe_parameterized_search(self):
        from urllib.parse import quote
        code,data,_=request('GET','/api/productos?q='+quote("' OR 1=1; DROP TABLE productos; --"));self.assertEqual(code,200);self.assertEqual(data['total'],0)
        self.assertEqual(request('GET','/api/health')[0],200)
    def test_11_invalid_edit_does_not_modify_record(self):
        product,_=self.create();path='/api/productos/'+str(product['id'])
        self.assertEqual(request('PUT',path,self.valid(codigo=product['codigo'],stock=-9))[0],400)
        self.assertEqual(request('GET',path)[1]['stock'],7)
    def test_12_postgres_saved_values_and_api_headers(self):
        product,_=self.create(precio='0.10',stock=0);code,data,headers=request('GET','/api/productos/'+str(product['id']))
        self.assertEqual(data['precio'],'0.10');self.assertEqual(headers.get('Cache-Control'),'no-store');self.assertEqual(headers.get('X-Content-Type-Options'),'nosniff')
        self.assertIn('creado_en',data);self.assertIn('actualizado_en',data)

if __name__=='__main__':unittest.main(verbosity=2)
