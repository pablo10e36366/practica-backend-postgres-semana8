"""Se ejecuta una vez antes de iniciar los trabajadores de Gunicorn."""
from .db import make_engine, metadata

if __name__ == '__main__':
    engine = make_engine()
    try:
        metadata.create_all(engine)
        print('Esquema de productos preparado en PostgreSQL.', flush=True)
    finally:
        engine.dispose()
