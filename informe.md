# TAS8 · Despliegue de un backend con base de datos local

**Estudiante:** Pablo Mateo Ortega Loja<br>
**Institución:** Instituto Sudamericano<br>
**Carrera:** Desarrollo de Software · **Semestre:** 4<br>
**Asignatura:** Tendencias Tecnológicas · **Semana:** 8<br>
**Fecha:** 14 de diciembre de 2026

## 1. Objetivo y resultado

Desplegar una aplicación backend mediante Docker y Docker Compose, conectarla a PostgreSQL y administrar sus datos desde pgAdmin. Para la práctica desarrollé **Bodega**, un inventario con operaciones para crear, consultar, editar y eliminar productos.

La solución quedó ejecutándose en el equipo local con tres servicios saludables, una red personalizada y dos volúmenes. Comprobé el CRUD mediante el navegador y peticiones HTTP, consulté los mismos datos en pgAdmin y recreé los contenedores para verificar su persistencia. También construí dos imágenes de la aplicación y comparé su tamaño.

| Requisito de la actividad | Implementación y evidencia |
| --- | --- |
| PostgreSQL y pgAdmin con Docker Compose | Servicios `postgres` y `pgadmin`; capturas 1, 3, 8 y 9 |
| Volúmenes y red entre servicios | `postgres_data`, `pgadmin_data` y `red_backend`; capturas 3, 14 y 15 |
| Backend con CRUD de una tabla | API REST sobre `productos`; capturas 5, 10, 11 y 12 |
| Construir la imagen y ejecutar el contenedor | [Dockerfile](Dockerfile) y servicio `backend`; capturas 2 y 3 |
| Variables en `.env` | Archivo privado generado desde [scripts/preparar.py](scripts/preparar.py); ejemplo público en [.env.example](.env.example) |
| Investigar y aplicar multi-stage | Etapas `builder` y `runtime`; comparación real en la captura 4 |
| Verificar la conservación de datos | Mismo registro antes y después de `down` y `up`; capturas 13 a 15 |

## 2. Entorno y arquitectura

La práctica se realizó en **Windows con Docker Desktop y contenedores Linux**. El motor y el cliente Docker reportaron la versión **29.4.1**, y Docker Compose reportó **v5.1.3**. No fue necesario utilizar la máquina virtual de otras prácticas.

| Componente | Tecnología utilizada | Función |
| --- | --- | --- |
| Backend | Python 3.12, Flask 3.1.3 y Gunicorn 27.0.1 | Atender peticiones HTTP y ejecutar el CRUD |
| Acceso a datos | SQLAlchemy 2.1.10 y psycopg2 2.9.13 | Ejecutar operaciones parametrizadas en PostgreSQL |
| Base de datos | Imagen `postgres:16`; servidor observado 16.15 | Guardar los productos |
| Administración | Imagen `dpage/pgadmin4:9.20` | Conectarse al servidor y consultar tablas |
| Automatización | Dockerfile y Docker Compose | Construir y coordinar los servicios |

```mermaid
flowchart LR
    N["Navegador en Windows"] -->|"localhost:8088"| B["Backend Flask + Gunicorn · 8000"]
    N -->|"localhost:5058"| A["pgAdmin · 80"]
    subgraph RED["Red Docker: tas8-backend_red_backend"]
        B -->|"postgres:5432"| P["PostgreSQL · inventario"]
        A -->|"postgres:5432"| P
    end
    P --> V[("postgres_data")]
    A --> W[("pgadmin_data")]
```

El navegador envía peticiones al backend. Este valida los datos y utiliza el usuario `inventario_app` para operar en PostgreSQL. pgAdmin es otro cliente de esa misma base: permite revisar la información sin pasar por la interfaz del inventario.

Los servicios se encuentran por su nombre dentro de la red. Por eso se configura **`DB_HOST=postgres`**, y el host de conexión en pgAdmin también es **`postgres`**. Las publicaciones de los puertos web se limitaron a `127.0.0.1`; el puerto 5432 de PostgreSQL no se publicó en Windows.

**Evidencia 1.** Versiones, validación del archivo Compose y listado de sus tres servicios.

![Entorno Docker y configuración válida](evidencias/01-entorno-docker-y-servicios.png)

## 3. Configuración de las variables y la base de datos

Organicé el proyecto en una carpeta independiente y ejecuté:

```powershell
python scripts/preparar.py
docker compose config --quiet
```

El script creó `.env` con tres contraseñas aleatorias diferentes: administrador PostgreSQL, usuario de aplicación y acceso a pgAdmin. No las incluí en el informe ni en el repositorio. Para consultar el acceso en el equipo original se utiliza el archivo privado `.local/CREDENCIALES_PRIVADAS.txt`.

| Variables | Uso |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Crear la base `inventario` y su administrador inicial |
| `APP_DB_USER`, `APP_DB_PASSWORD` | Crear la cuenta `inventario_app`, sin privilegios de superusuario |
| `PGADMIN_DEFAULT_EMAIL`, `PGADMIN_DEFAULT_PASSWORD` | Acceder al panel de pgAdmin |
| `BACKEND_PORT`, `PGADMIN_PORT` | Definir los puertos locales 8088 y 5058 |

Compose pasa al backend las variables `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` y `DB_PASSWORD`. Las credenciales llegan cuando se ejecuta el contenedor; no se incorporan al Dockerfile ni se copian a su imagen.

El archivo [postgres/01-app-user.sh](postgres/01-app-user.sh) prepara el usuario de aplicación durante la inicialización del volumen. Después, `python -m app.init_db` crea la tabla antes de iniciar Gunicorn. Las variables de inicialización no cambian automáticamente las contraseñas de una base que ya estaba creada.

### Tabla `productos`

| Campo | Tipo | Propósito |
| --- | --- | --- |
| `id` | Entero, clave primaria | Identificar el producto |
| `codigo` | Texto de hasta 20 caracteres, único | Evitar códigos repetidos |
| `nombre` | Texto de hasta 100 caracteres | Nombre del producto |
| `descripcion` | Texto | Descripción; la API admite hasta 500 caracteres |
| `precio` | `NUMERIC(10,2)` | Guardar el precio con dos decimales |
| `stock` | Entero | Guardar existencias entre 0 y 1 000 000 |
| `creado_en`, `actualizado_en` | Fecha y hora con zona | Registrar creación y modificación |

La API rechaza datos incompletos, precios negativos, cantidades fraccionarias y códigos duplicados. La base también contiene restricciones de integridad. El precio se devuelve como texto con dos decimales para conservar su representación exacta.

## 4. Construcción de la imagen y aplicación de multi-stage

Investigando la técnica encontré que cada instrucción `FROM` puede iniciar una etapa, y `COPY --from` permite trasladar los artefactos necesarios a otra imagen. Esto permite separar las herramientas de construcción del entorno de ejecución. [Documentación oficial de Docker sobre multi-stage](https://docs.docker.com/build/building/multi-stage/).

Apliqué dos etapas en el [Dockerfile](Dockerfile):

1. **`builder`:** instala `build-essential` y `libpq-dev`, crea `/opt/venv` e instala las dependencias. En esta etapa se compila el controlador `psycopg2`.
2. **`runtime`:** parte de una imagen nueva de Python, instala `libpq5`, copia el entorno virtual y la aplicación, y ejecuta Gunicorn como el usuario `backend`, con UID 10001.

La imagen final no contiene el compilador `gcc`. Además, [.dockerignore](.dockerignore) excluye las variables privadas, dependencias locales y evidencias del contexto de construcción.

**Evidencia 2.** Dockerfile aplicado, con las dos etapas, copia del entorno virtual y usuario no privilegiado.

![Dockerfile con builder y runtime](evidencias/02-dockerfile-multietapa.png)

### Comparación real de las dos versiones

Para evaluar el resultado construí también [Dockerfile.simple](Dockerfile.simple), que utiliza la misma aplicación y dependencias, pero conserva las herramientas de compilación en una sola etapa:

```powershell
docker build -f Dockerfile.simple -t tas8-backend:single-stage .
docker build -f Dockerfile -t tas8-backend:multistage .
python scripts/medir_imagenes.py
```

| Imagen construida | Tamaño mostrado por `docker image ls` | Compilador `gcc` |
| --- | --- | --- |
| `tas8-backend:single-stage` | 693 MB | `/usr/bin/gcc` |
| `tas8-backend:multistage` | 256 MB | No instalado |

La reducción calculada fue **(693 − 256) / 693 × 100 ≈ 63,06 %**. Son los valores redondeados que muestra el mismo motor Docker local; el resultado se conserva en [medicion_imagenes.json](medicion_imagenes.json). Una reconstrucción posterior puede variar por actualizaciones de las imágenes base y de los paquetes del sistema.

El ahorro corresponde a la imagen final. Las etapas intermedias y la caché de construcción todavía pueden ocupar espacio en el equipo.

**Evidencia 4.** Medición de las imágenes reales y comprobación de la ausencia del compilador en la versión multietapa.

![Comparación de imágenes y reducción observada](evidencias/04-comparacion-real-de-imagenes.png)

## 5. Despliegue con Docker Compose

El archivo [docker-compose.yml](docker-compose.yml) define los tres servicios, las variables, la red `red_backend` de tipo bridge y estos volúmenes:

| Volumen | Montaje | Información que conserva |
| --- | --- | --- |
| `postgres_data` | `/var/lib/postgresql/data` | Bases de datos de PostgreSQL |
| `pgadmin_data` | `/var/lib/pgadmin` | Configuración y cuentas de pgAdmin |

Ejecuté la construcción y el arranque mediante:

```powershell
docker compose up -d --build --wait --wait-timeout 600
docker compose ps
```

Configuré `pg_isready` para PostgreSQL, una petición al endpoint de salud para el backend y una comprobación HTTP para pgAdmin. El backend y pgAdmin esperan que PostgreSQL esté saludable. Esto evita confundir un contenedor iniciado con un servicio listo para recibir conexiones. [Orden de inicio y healthchecks en Docker Compose](https://docs.docker.com/compose/how-tos/startup-order/).

Los tres servicios quedaron saludables. También comprobé que pertenecían a la misma red y que el backend se ejecutaba como `uid=10001(backend)`, con su sistema de archivos raíz en modo de solo lectura y un directorio temporal separado.

**Evidencia 3.** Contenedores, puertos locales, miembros de la red, volúmenes y usuario del backend.

![Servicios saludables, red y volúmenes](evidencias/03-contenedores-red-volumenes-y-usuario.png)

## 6. Verificación de la aplicación y su CRUD

Abrí **<http://localhost:8088/>**. Desde el formulario creé productos, modifiqué un registro y eliminé un producto temporal después de confirmar la acción. También comprobé la búsqueda y la visualización en pantalla móvil.

El inventario quedó con cuatro productos ficticios de demostración y el registro `PERSIST-TAS8`, destinado a la prueba de persistencia. Estos datos se guardaron en PostgreSQL; no dependen del almacenamiento del navegador.

**Evidencia 5.** Inventario conectado a PostgreSQL, productos guardados y controles del CRUD.

![Interfaz del inventario Bodega](evidencias/05-inventario-crud-con-postgresql.png)

**Evidencia 6.** Documentación disponible en **<http://localhost:8088/docs>**.

![Documentación de los endpoints](evidencias/06-documentacion-api-rest.png)

**Evidencia 7.** Comprobación de la interfaz en una pantalla de 390 píxeles de ancho.

<img src="evidencias/07-interfaz-movil.png" alt="Inventario en pantalla móvil" width="390">

### Endpoints implementados

| Método y ruta | Operación | Respuesta correcta |
| --- | --- | --- |
| `GET /api/health` | Comprobar conexión real con PostgreSQL | `200` |
| `GET /api/productos` | Listar o buscar con `?q=` | `200` |
| `GET /api/productos/{id}` | Consultar un producto | `200` |
| `POST /api/productos` | Crear un producto | `201` y cabecera `Location` |
| `PUT /api/productos/{id}` | Actualizar un producto | `200` |
| `DELETE /api/productos/{id}` | Eliminar un producto | `204`, sin cuerpo |

Si el registro no existe, la API devuelve `404`; ante datos incorrectos devuelve `400`; un código duplicado produce `409`, y un cuerpo que no se envía como JSON produce `415`.

### Pruebas automatizadas y peticiones HTTP

Ejecuté **12 pruebas de integración** de [tests/test_api.py](tests/test_api.py) contra la aplicación y PostgreSQL reales. Todas aprobaron: conexión, ciclo CRUD, búsqueda, duplicados, validación de cantidades y precios, campos obligatorios, JSON, límites, consultas parametrizadas, edición inválida y conservación de decimales y fechas.

Además, las **7 comprobaciones de interfaz** aprobaron: conexión visible, creación y edición, eliminación, búsqueda, documentación, pantalla móvil y ausencia de errores JavaScript durante las operaciones. Los registros temporales de las pruebas se retiraron al finalizar.

**Evidencia 10.** Resultado de las doce pruebas de integración: `OK`.

![Doce pruebas HTTP aprobadas](evidencias/10-doce-pruebas-api-aprobadas.png)

Desde PowerShell realicé otra demostración con el producto temporal `CAP-API`. Su creación devolvió `201` y se pudo consultar por el identificador asignado.

**Evidencia 11.** Creación y consulta del registro mediante HTTP.

![POST 201 y consulta del producto](evidencias/11-api-post-201-y-get-200.png)

Después actualicé el producto (`200`), lo eliminé (`204`) y consulté otra vez el mismo identificador (`404`). Así comprobé el ciclo completo sin dejar ese registro en el inventario.

**Evidencia 12.** Actualización, eliminación y respuesta de registro inexistente.

![PUT 200, DELETE 204 y consulta posterior 404](evidencias/12-api-put-200-delete-204-y-get-404.png)

## 7. Conexión de pgAdmin a PostgreSQL

Abrí **<http://localhost:5058/>** e inicié sesión con el correo y la contraseña configurados de forma privada. El registro del servidor se preparó mediante `pgadmin/servers.json`, montado sin contraseña dentro del contenedor. El despliegue oficial permite configurar el acceso inicial con variables y suministrar archivos de registro de servidores. [Documentación oficial de pgAdmin en contenedores](https://www.pgadmin.org/docs/pgadmin4/pgadmin-4-9.20/container_deployment.html).

Utilicé los siguientes datos para la conexión a PostgreSQL:

| Parámetro | Valor |
| --- | --- |
| Nombre visible | TAS8 - PostgreSQL del inventario |
| Host | `postgres` |
| Puerto | `5432` |
| Base de datos | `inventario` |
| Usuario | `inventario_app` |
| Contraseña | Valor privado de `APP_DB_PASSWORD` |

La cuenta de acceso a pgAdmin y el usuario de PostgreSQL cumplen funciones diferentes: la primera abre el panel, y el segundo autoriza la conexión a la base.

**Evidencia 8.** Conexión del servidor y panel de actividad de PostgreSQL.

![pgAdmin conectado al servidor](evidencias/08-pgadmin-conexion-postgresql.png)

Abrí **Query Tool Workspace**, completé la conexión y ejecuté:

```sql
SELECT id, codigo, nombre, precio, stock
FROM public.productos
ORDER BY id;
```

El resultado mostró los **cinco productos** guardados por la aplicación. Entre ellos apareció `PERSIST-TAS8`, con precio `14.90` y existencias `18`. Esto verificó una conexión funcional y la coincidencia entre la interfaz web y la base consultada desde pgAdmin.

**Evidencia 9.** Consulta SQL ejecutada en pgAdmin y cinco filas recuperadas.

![Consulta real de productos en pgAdmin](evidencias/09-pgadmin-consulta-productos.png)

## 8. Prueba de persistencia al recrear los contenedores

Los volúmenes guardan datos independientemente de la vida del contenedor. Para comprobarlo en esta práctica conservé el volumen y retiré los contenedores, en lugar de limitarme a recargar el navegador. [Persistencia mediante volúmenes en Docker](https://docs.docker.com/engine/storage/volumes/).

Primero consulté el registro testigo desde la API y desde PostgreSQL. Guardé sus valores y los identificadores de los tres contenedores para compararlos después.

**Evidencia 13.** Registro `PERSIST-TAS8` antes de la recreación y consulta directa de la tabla.

![Producto testigo antes de retirar los contenedores](evidencias/13-registro-testigo-antes-de-recrear.png)

Ejecuté:

```powershell
docker compose down
docker volume ls --filter label=com.docker.compose.project=tas8-backend
docker compose up -d --wait --wait-timeout 600
```

Usé `down` **sin `-v`**, por lo que los dos volúmenes se conservaron. Los contenedores y la red se crearon nuevamente en el siguiente arranque.

**Evidencia 14.** Retirada de los contenedores y permanencia de los volúmenes.

![Volúmenes conservados después de docker compose down](evidencias/14-contenedores-retirados-volumenes-conservados.png)

Tras el nuevo inicio comparé el registro completo y los identificadores. Los tres contenedores tenían identificadores diferentes, mientras que el producto conservó su identificador, código, nombre, descripción, precio, existencias y fechas.

Las fechas que devuelve la API están expresadas en UTC. Por la diferencia de cinco horas, una captura de la noche del 14 de diciembre en Ecuador puede mostrar el 15 de diciembre en esos campos.

**Evidencia 15.** Servicios recreados y comprobación de igualdad del registro antes y después.

![Datos conservados con contenedores nuevos](evidencias/15-datos-conservados-con-contenedores-nuevos.png)

El resultado demuestra persistencia en el volumen de este laboratorio. No reemplaza una copia de seguridad: borrar el volumen también eliminaría la información almacenada.

## 9. Ajustes realizados y límites

Durante el primer inicio, pgAdmin necesitó varios minutos para preparar su configuración. Amplié el período inicial de su comprobación de salud y utilicé `--wait-timeout 600`, sin dar por terminada la instalación hasta que estuviera disponible.

La versión instalada de Gunicorn intentaba crear un socket de control en el directorio del usuario. Como el backend utiliza un sistema de archivos raíz de solo lectura, configuré **`--no-control-socket`**. Después reconstruí la imagen y verifiqué el arranque y el CRUD conservando esa restricción.

El inventario es una demostración local sin inicio de sesión. No lo presento como un servicio listo para Internet. El alcance de la actividad es automatizar el backend y su base de datos en el computador local; los puertos web están restringidos a ese equipo y las contraseñas permanecen fuera del repositorio.

## 10. Conclusiones y entrega

Aprendí a coordinar un backend, PostgreSQL y pgAdmin en una misma solución de Compose. La comunicación depende de los nombres de servicio y de la red; la conservación de la información depende de los volúmenes. Las comprobaciones de salud ayudan a esperar a que los servicios estén listos antes de utilizarlos.

La construcción multietapa permitió retirar las herramientas de compilación de la imagen final y reducir su tamaño en aproximadamente un 63 %. El CRUD, las consultas en pgAdmin y la recreación de los contenedores aportaron evidencias prácticas del funcionamiento de la solución.

Para la entrega se utiliza el **enlace a este informe Markdown** y se adjunta un **audio MP3 de al menos 60 segundos, grabado con la voz del estudiante**, explicando lo aprendido. Preparé un [guion de apoyo](guion_audio.md); la grabación es un archivo adicional que debe adjuntarse en la plataforma.

El código, los archivos de despliegue y las instrucciones para reproducir la práctica se encuentran en el [README del repositorio](README.md). Los resultados comprobables también se resumen en [verificacion.json](verificacion.json).
