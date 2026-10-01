# FutBot Backend

Backend de FutBot desarrollado con FastAPI y SQLAlchemy.

## Requisitos

- Python 3.10 o superior
- `make`

## Instalacion

Desde la raiz del proyecto, crea el entorno virtual e instala las dependencias:

```bash
make install
```

## Ejecutar el proyecto

Levanta la API en modo desarrollo:

```bash
make run
```

La aplicacion estara disponible en:

- http://localhost:8000
- Documentacion Swagger: http://localhost:8000/docs

`make run` utiliza `ENVIRONMENT=development` y habilita la recarga automatica.

## Entornos y base de datos

El entorno se selecciona mediante la variable `ENVIRONMENT`:

| Entorno | Base de datos |
| --- | --- |
| `test` | `database_test.sqlite` |
| `development` | `database_development.sqlite` |
| `production` | `database.sqlite` |

El vínculo Partido–EquipoEnPartido usa `equipos_en_partido.partido_id`; los antiguos campos `equipo_izq_id` y `equipo_der_id` ya no forman parte del modelo. `Base.metadata.create_all()` crea tablas faltantes, pero no migra una base SQLite existente. Si tenés una base creada con el esquema anterior, respaldala y migrala antes de usar este modelo; no la borres si necesitás conservar sus datos.

## Tests

Ejecuta los tests usando el entorno de pruebas:

```bash
make test
```

El entorno `test` solo se aplica al proceso de pytest y no modifica la terminal del usuario.

## Otros comandos

```bash
make compile  # Comprueba la compilacion de los archivos Python
make clean    # Elimina caches, archivos .pyc y las bd .sqlite
```

## Estructura principal

```text
Src/
├── app.py        # aplicacion FastAPI
├── config/       # configuraciónes de la aplicación.
├── endpoints/    # endpoints de la API.
├── models/       # modelos de la base de datos.
├── schemas/      # esquemas de entrada y salida de la API.
├── services/     # lógica de negocio.
├── tests/        # tests
└── utils/        # helpers reutilizables
```

