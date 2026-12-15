"""Bodega: API REST de productos y una interfaz para comprobar el CRUD."""
from decimal import Decimal, InvalidOperation
import re
from flask import Flask, jsonify, render_template, request, url_for
from sqlalchemy import delete, insert, or_, select, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException
from .db import make_engine, productos


class ApiError(Exception):
    def __init__(self, message, status=400, details=None):
        self.message, self.status, self.details = message, status, details


def serialize(row):
    item = dict(row)
    item['precio'] = format(item['precio'], '.2f')
    for key in ['creado_en', 'actualizado_en']:
        item[key] = item[key].isoformat()
    return item


def validate_product():
    if not request.is_json:
        raise ApiError('Envía el cuerpo como application/json.', 415)
    payload = request.get_json()
    if not isinstance(payload, dict):
        raise ApiError('El cuerpo debe ser un objeto JSON.')
    allowed = {'codigo', 'nombre', 'descripcion', 'precio', 'stock'}
    if set(payload) - allowed:
        raise ApiError('El cuerpo contiene campos no admitidos.')
    errors = {}
    code = payload.get('codigo')
    code = code.strip().upper() if isinstance(code, str) else ''
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{1,19}', code):
        errors['codigo'] = 'Usa entre 2 y 20 letras, números o guiones.'
    name = payload.get('nombre')
    name = name.strip() if isinstance(name, str) else ''
    if not 2 <= len(name) <= 100:
        errors['nombre'] = 'El nombre debe tener entre 2 y 100 caracteres.'
    description = payload.get('descripcion', '')
    if not isinstance(description, str) or len(description) > 500:
        errors['descripcion'] = 'La descripción admite hasta 500 caracteres.'
    else:
        description = description.strip()
    price = None
    try:
        value = payload.get('precio')
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise InvalidOperation
        price = Decimal(str(value))
        if not price.is_finite() or price < 0 or price > Decimal('99999999.99'):
            raise InvalidOperation
        if price.quantize(Decimal('0.01')) != price:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        errors['precio'] = 'Usa un precio no negativo, con un máximo de dos decimales.'
    stock = payload.get('stock')
    if isinstance(stock, bool) or not isinstance(stock, int) or not 0 <= stock <= 1000000:
        errors['stock'] = 'Las existencias deben ser un entero entre 0 y 1000000.'
    if errors:
        raise ApiError('Revisa los datos del producto.', 400, errors)
    return {'codigo': code, 'nombre': name, 'descripcion': description, 'precio': price, 'stock': stock}


def create_app():
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=32 * 1024, JSON_SORT_KEYS=False)
    engine = make_engine()
    app.extensions['db_engine'] = engine

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/')
    def home():
        return render_template('index.html')

    @app.get('/docs')
    def docs():
        return render_template('docs.html')

    @app.get('/api/health')
    def health():
        with engine.connect() as connection:
            connection.execute(text('SELECT 1'))
        return jsonify(ok=True, database='postgresql')

    @app.get('/api/productos')
    def list_products():
        query = request.args.get('q', '').strip()
        if len(query) > 100:
            raise ApiError('La búsqueda admite hasta 100 caracteres.')
        statement = select(productos).order_by(productos.c.id.desc())
        if query:
            pattern = '%' + query + '%'
            statement = statement.where(or_(productos.c.codigo.ilike(pattern), productos.c.nombre.ilike(pattern)))
        with engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()
        return jsonify(datos=[serialize(row) for row in rows], total=len(rows))

    @app.get('/api/productos/<int:product_id>')
    def get_product(product_id):
        with engine.connect() as connection:
            row = connection.execute(select(productos).where(productos.c.id == product_id)).mappings().first()
        if row is None:
            raise ApiError('El producto no existe.', 404)
        return jsonify(serialize(row))

    @app.post('/api/productos')
    def create_product():
        data = validate_product()
        with engine.begin() as connection:
            row = connection.execute(insert(productos).values(**data).returning(productos)).mappings().one()
        response = jsonify(serialize(row))
        response.status_code = 201
        response.headers['Location'] = url_for('get_product', product_id=row['id'])
        return response

    @app.put('/api/productos/<int:product_id>')
    def update_product(product_id):
        data = validate_product()
        with engine.begin() as connection:
            row = connection.execute(update(productos).where(productos.c.id == product_id).values(**data).returning(productos)).mappings().first()
        if row is None:
            raise ApiError('El producto no existe.', 404)
        return jsonify(serialize(row))

    @app.delete('/api/productos/<int:product_id>')
    def delete_product(product_id):
        with engine.begin() as connection:
            row = connection.execute(delete(productos).where(productos.c.id == product_id).returning(productos.c.id)).first()
        if row is None:
            raise ApiError('El producto no existe.', 404)
        return '', 204

    @app.errorhandler(ApiError)
    def api_error(error):
        body = {'error': error.message}
        if error.details:
            body['detalles'] = error.details
        return jsonify(body), error.status

    @app.errorhandler(IntegrityError)
    def integrity_error(_error):
        return jsonify(error='El código ya existe o los datos incumplen una restricción.'), 409

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        app.logger.error('Error de acceso a PostgreSQL: %s', type(error).__name__)
        return jsonify(error='No se pudo acceder a PostgreSQL. Revisa los servicios.'), 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    return app
