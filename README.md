# TAS8 · Backend con PostgreSQL y pgAdmin

Práctica de **Pablo Mateo Ortega Loja**, Instituto Sudamericano, Tendencias Tecnológicas, semana 8.

**[Leer el informe con las capturas](informe.md)** · **[Guion para grabar el audio](guion_audio.md)**

Aplicación de inventario con API REST y una interfaz para crear, consultar, editar y eliminar productos. Los datos se guardan en PostgreSQL; pgAdmin permite revisarlos desde su panel. Docker Compose inicia los tres servicios en el equipo local.

## Iniciar en Windows

Necesitas Docker Desktop iniciado, Docker Compose y Python 3 para preparar las credenciales. La aplicación y sus dependencias se ejecutan dentro de Docker.

```powershell
git clone https://github.com/pablo10e36366/practica-backend-postgres-semana8.git
cd practica-backend-postgres-semana8
python scripts/preparar.py
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 600
docker compose ps
```

El primer arranque descarga imágenes, compila el controlador de PostgreSQL e inicializa pgAdmin; puede tardar varios minutos. El script genera `.env` con contraseñas aleatorias y registra el servidor en `pgadmin/servers.json`. Si `.env` ya existe, conserva sus valores. También puedes copiar `.env.example` a `.env` y reemplazar sus tres contraseñas antes de ejecutar el script.

| Recurso | Dirección local |
| --- | --- |
| Inventario | <http://localhost:8088/> |
| Documentación de la API | <http://localhost:8088/docs> |
| Comprobación de conexión a PostgreSQL | <http://localhost:8088/api/health> |
| pgAdmin | <http://localhost:5058/> |

Son direcciones de tu propio computador: no publican la aplicación en Internet. Los puertos se pueden cambiar en `.env`. PostgreSQL no publica su puerto en Windows.

## Entrar a pgAdmin

Abre **`.local/CREDENCIALES_PRIVADAS.txt`** en tu computador para consultar el correo y la contraseña de pgAdmin. Este archivo y `.env` están excluidos de Git.

1. Abre pgAdmin e inicia sesión con esas credenciales.
2. Expande **Laboratorio de Pablo Ortega** y conecta **TAS8 - PostgreSQL del inventario**.
3. Si solicita la contraseña del servidor, utiliza la **contraseña de aplicación**, que corresponde a `inventario_app`.
4. Para una consulta, abre **Query Tool Workspace** y selecciona el servidor existente o completa esta conexión:

| Campo | Valor |
| --- | --- |
| Server Name | TAS8 - PostgreSQL del inventario |
| Host name/address | `postgres` |
| Port | `5432` |
| Database | `inventario` |
| User | `inventario_app` |
| Password | Contraseña de aplicación de tu archivo privado |

```sql
SELECT id, codigo, nombre, precio, stock
FROM public.productos
ORDER BY id;
```

Dentro de Docker se usa `postgres`, el nombre del servicio. `localhost` dentro de pgAdmin apuntaría al propio contenedor de pgAdmin.

## Probar el CRUD

Crea un producto desde la página inicial, edítalo y elimínalo con el botón correspondiente. También puedes usar PowerShell:

```powershell
$body = @{codigo='PRUEBA-01';nombre='Producto de prueba';precio='4.50';stock=3} | ConvertTo-Json
$producto = Invoke-RestMethod http://localhost:8088/api/productos -Method Post -ContentType application/json -Body $body
Invoke-RestMethod "http://localhost:8088/api/productos/$($producto.id)"
$body = @{codigo='PRUEBA-01';nombre='Producto editado';precio='5.75';stock=9} | ConvertTo-Json
Invoke-RestMethod "http://localhost:8088/api/productos/$($producto.id)" -Method Put -ContentType application/json -Body $body
Invoke-RestMethod "http://localhost:8088/api/productos/$($producto.id)" -Method Delete
```

Pruebas de integración contra la API y PostgreSQL reales:

```powershell
python tests/test_api.py
```

Las pruebas crean sus propios registros temporales y los eliminan al terminar. Un clon nuevo no incluye los datos de demostración del computador donde se realizó el informe.

## Comparar las imágenes

```powershell
docker build -f Dockerfile.simple -t tas8-backend:single-stage .
docker build -f Dockerfile -t tas8-backend:multistage .
python scripts/medir_imagenes.py
```

La medición de esta práctica fue **693 MB frente a 256 MB**, una reducción aproximada del **63,06 %**, usando los valores redondeados de `docker image ls` en el mismo motor. El script comprueba además que la imagen final no contiene `gcc`. Una nueva construcción puede variar si cambian las imágenes base o los paquetes de los repositorios.

## Detener y volver a iniciar

```powershell
docker compose stop
docker compose up -d --wait --wait-timeout 600
```

Para retirar los contenedores conservando los volúmenes:

```powershell
docker compose down
docker compose up -d --wait --wait-timeout 600
```

Conserva los volúmenes `postgres_data` y `pgadmin_data`. La opción `down -v` los elimina y borra sus datos; no se utiliza en la prueba de persistencia.

## Archivos principales

```text
app/                       API, interfaz y esquema SQLAlchemy
postgres/01-app-user.sh     Creación del usuario limitado de la aplicación
pgadmin/servers.json        Registro del servidor, sin contraseña
scripts/preparar.py         Preparación local de variables y credenciales
scripts/medir_imagenes.py   Comparación real de imágenes
tests/test_api.py           Doce pruebas de integración HTTP
Dockerfile                 Construcción multietapa
Dockerfile.simple          Versión de una etapa para comparar
docker-compose.yml         Servicios, red, volúmenes y comprobaciones de salud
.env.example               Ejemplo de configuración sin contraseñas reales
evidencias/                Capturas de la práctica
informe.md                 Informe de entrega
guion_audio.md             Texto de apoyo para grabar el audio propio
```

Las variables de inicialización de PostgreSQL y el script de creación de usuarios se aplican al crear un volumen vacío. Cambiar una contraseña solamente en `.env` después del primer inicio no modifica automáticamente la contraseña guardada en PostgreSQL.

Es un laboratorio local sin autenticación en el inventario. Antes de una publicación en Internet necesitaría, entre otras medidas, control de acceso y HTTPS. El backend utiliza consultas parametrizadas, validación de datos y un usuario PostgreSQL sin privilegios de superusuario; dentro del contenedor se ejecuta como usuario no privilegiado.
