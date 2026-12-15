"""Esquema y conexión PostgreSQL; las credenciales llegan del entorno."""
import os
from sqlalchemy import (CheckConstraint, Column, DateTime, Integer, MetaData,
                        Numeric, String, Table, Text, create_engine, func)
from sqlalchemy.engine import URL

metadata = MetaData()
productos = Table(
    'productos', metadata,
    Column('id', Integer, primary_key=True),
    Column('codigo', String(20), nullable=False, unique=True),
    Column('nombre', String(100), nullable=False),
    Column('descripcion', Text, nullable=False, server_default=''),
    Column('precio', Numeric(10, 2), nullable=False),
    Column('stock', Integer, nullable=False),
    Column('creado_en', DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column('actualizado_en', DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()),
    CheckConstraint('precio >= 0', name='precio_no_negativo'),
    CheckConstraint('stock >= 0 AND stock <= 1000000', name='stock_valido'),
    CheckConstraint('char_length(nombre) BETWEEN 2 AND 100', name='nombre_valido'),
)


def make_engine():
    required = ['DB_HOST', 'DB_NAME', 'DB_USER', 'DB_PASSWORD']
    if any(not os.environ.get(key) for key in required):
        raise RuntimeError('Configura las variables de conexión de PostgreSQL.')
    url = URL.create('postgresql+psycopg2', username=os.environ['DB_USER'],
                     password=os.environ['DB_PASSWORD'], host=os.environ['DB_HOST'],
                     port=int(os.environ.get('DB_PORT', '5432')), database=os.environ['DB_NAME'])
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5,
                         connect_args={'connect_timeout': 5}, echo=False)
