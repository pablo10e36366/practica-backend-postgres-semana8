"""Genera credenciales locales sin publicarlas ni imprimir sus valores."""
from pathlib import Path
import json,secrets
B=Path(__file__).resolve().parent.parent
private=B/'.local';private.mkdir(exist_ok=True)
envfile=B/'.env'
if not envfile.exists():
    values={'POSTGRES_DB':'inventario','POSTGRES_USER':'tas8_admin','POSTGRES_PASSWORD':secrets.token_urlsafe(24),
            'APP_DB_USER':'inventario_app','APP_DB_PASSWORD':secrets.token_urlsafe(24),
            'PGADMIN_DEFAULT_EMAIL':'pmortega@sudamericano.edu.ec','PGADMIN_DEFAULT_PASSWORD':secrets.token_urlsafe(24),
            'BACKEND_PORT':'8088','PGADMIN_PORT':'5058'}
    envfile.write_text('\n'.join(k+'='+v for k,v in values.items())+'\n',encoding='utf-8',newline='\n')
else:
    values=dict(line.split('=',1) for line in envfile.read_text(encoding='utf-8').splitlines() if line and not line.startswith('#'))
config={'Servers':{'1':{'Name':'TAS8 - PostgreSQL del inventario','Group':'Laboratorio de Pablo Ortega',
                       'Host':'postgres','Port':5432,'MaintenanceDB':values['POSTGRES_DB'],'Username':values['APP_DB_USER'],'SSLMode':'prefer'}}}
(B/'pgadmin/servers.json').write_text(json.dumps(config,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
lines=['ACCESO PRIVADO - TAS8','Backend: http://localhost:'+values['BACKEND_PORT'],'pgAdmin: http://localhost:'+values['PGADMIN_PORT'],
       'Correo de pgAdmin: '+values['PGADMIN_DEFAULT_EMAIL'],'Contraseña de pgAdmin: '+values['PGADMIN_DEFAULT_PASSWORD'],
       'Servidor PostgreSQL dentro de Docker: postgres:5432','Base: '+values['POSTGRES_DB'],
       'Usuario de aplicación: '+values['APP_DB_USER'],'Contraseña de aplicación: '+values['APP_DB_PASSWORD'],
       'Usuario administrador PostgreSQL: '+values['POSTGRES_USER'],'Contraseña administrador PostgreSQL: '+values['POSTGRES_PASSWORD'],
       'No publiques este archivo ni .env.']
(private/'CREDENCIALES_PRIVADAS.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('Configuración local y registro de pgAdmin preparados. Credenciales guardadas en .local/CREDENCIALES_PRIVADAS.txt.')
