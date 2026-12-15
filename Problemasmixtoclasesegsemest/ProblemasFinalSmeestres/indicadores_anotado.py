"""
==============================================================================
  SISTEMA DE INDICADORES ECONÓMICOS DE CHILE  -  VERSIÓN ANOTADA PARA ESTUDIAR
==============================================================================

Este archivo es el MISMO programa de la prueba "Prueba3v4_ApiRest", pero con
comentarios que explican cada línea y señalan dónde se ganan los puntos de
la rúbrica. El comportamiento del código NO cambió: solo se agregaron
comentarios.

DATOS DE LA PRUEBA (según el enunciado)
  - Asignatura: POO            - Duración: 90 minutos
  - Puntaje: 30 puntos = 10 ítems x 3 puntos
  - Exigencia: 60%  ->  18 puntos = nota 4,0
  - Librerías permitidas: sqlite3, datetime, requests (nada más)

CÓMO LEER ESTE ARCHIVO
  - Cada ÍTEM empieza con un recuadro que dice qué pide el enunciado y cómo
    se reparten sus 3 puntos.
  - Las marcas [PTO 1/3], [PTO 2/3] y [PTO 3/3] señalan la línea (o líneas)
    que cumplen cada punto de la rúbrica.
  - "ERROR COMÚN" avisa de cosas que suelen quitar puntos.
  - Los comentarios "PASO n" siguen el orden en que se ejecuta el código.

REQUISITOS
  - Python 3.10 o superior (por la sintaxis `dict | None` de los type hints).
  - pip install requests

MAPA GENERAL DEL FLUJO
  main()
   |-- inicializar_bd()                          (Ítem 1)
   |-- while True: menú                          (Ítem 10)
        |-- opción 1 -> obtener_indicador()      (Ítem 7: Cache-Aside)
        |                 |-- validar_parametros()   (Ítem 2)
        |                 |-- buscar_en_bd()         (Ítem 3)
        |                 |-- consultar_api()        (Ítems 4 y 5)
        |                 |-- guardar_en_bd()        (Ítem 6)
        |-- opción 2 -> cargar_ultimo_mes()      (Ítem 8)
        |-- opción 3 -> ver_historial_y_estadisticas()   (Ítem 10)
        |-- opción 4 -> salir

  El Ítem 9 (manejo de errores) no es una función aparte: está repartido en
  TODAS las funciones mediante try / except / finally.
"""

# ==============================================================================
# IMPORTACIONES (solo las librerías permitidas en la prueba)
# ==============================================================================
import sqlite3                  # Librería estándar para crear/consultar bases de datos SQLite (un archivo .db)
from datetime import datetime   # Convierte texto -> fecha (strptime) y fecha -> texto (strftime)
import requests                 # Librería externa que hace peticiones HTTP (GET) a la API REST


# ==============================================================================
# CONSTANTES
# Se escriben en MAYÚSCULAS por convención: indican "valor fijo que no cambia".
# Ventaja: si cambia la URL o el nombre de la BD, se modifica en UN solo lugar.
# ==============================================================================
DB_NAME = "indicadores.db"          # Archivo de la base de datos (se crea solo si no existe)
BASE_URL = "https://findic.cl/api"  # Parte fija de la URL; luego se le agrega /codigo o /codigo/fecha
TIMEOUT = 10                        # Segundos máximos de espera antes de rendirse (evita que el programa quede colgado)

# set (conjunto) = colección SIN elementos repetidos y con búsqueda muy rápida.
# Se usa para preguntar "¿este código está soportado?" con el operador `in`.
CODIGOS_VALIDOS = {
    "uf",
    "dolar",
    "euro",
    "utm",
    "ipc",
    "imacec",
    "tpm",
    "ivp",
    "libra_cobre",
    "tasa_desempleo",
    "dolar_intercambio",
    "ipsa",
    "yen",
    "bitcoin",
    "ethereum",
    "monero",
    "solana",
}

# Diccionario con cabeceras HTTP que viajan junto a la petición.
#   User-Agent: "me presento": quién está haciendo la consulta.
#   Accept:     "quiero la respuesta en formato JSON".
HEADERS = {
    "User-Agent": "SistemaIndicadoresChile/1.0 (Python requests)",
    "Accept": "application/json",
}


# ==============================================================================
# ÍTEM 1: Creación del esquema y conexión a SQLite  (3 puntos)
# ------------------------------------------------------------------------------
# El enunciado pide: función inicializar_bd() que cree (si no existe) el archivo
# indicadores.db y la tabla `indicadores` con: id (PK autoincremental),
# codigo (TEXT), nombre (TEXT), unidad_medida (TEXT), fecha (TEXT, YYYY-MM-DD),
# valor (REAL) y una restricción UNIQUE(codigo, fecha).
#
# Rúbrica:
#   [PTO 1/3] Conexión y cierre correcto
#   [PTO 2/3] Definición de tipos y clave primaria
#   [PTO 3/3] Restricción UNIQUE(codigo, fecha)
# ==============================================================================
def inicializar_bd() -> None:
    """Crea la base de datos indicadores.db y la tabla indicadores si no existen."""

    # `conn = None` ANTES del try es importante: si connect() fallara, la
    # variable `conn` igual existiría y el `finally` no daría otro error.
    conn = None
    try:
        # connect() abre la conexión. Si el archivo no existe, SQLite lo crea.
        conn = sqlite3.connect(DB_NAME)

        # El cursor es el "lápiz" con el que se escriben los comandos SQL.
        cursor = conn.cursor()

        # CREATE TABLE IF NOT EXISTS: crea la tabla solo si todavía no existe,
        # por eso se puede ejecutar muchas veces sin error ni pérdida de datos.
        # [PTO 2/3] id: INTEGER PRIMARY KEY AUTOINCREMENT -> identificador único
        #           que SQLite incrementa solo (1, 2, 3...).
        #           TEXT = texto, REAL = número decimal, NOT NULL = obligatorio.
        # [PTO 3/3] UNIQUE(codigo, fecha) -> no pueden existir dos filas con el
        #           mismo código Y la misma fecha. Esto evita duplicados.
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS indicadores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT NOT NULL,
                nombre TEXT NOT NULL,
                unidad_medida TEXT NOT NULL,
                fecha TEXT NOT NULL,
                valor REAL NOT NULL,
                UNIQUE(codigo, fecha)
            )
            """
        )

        # commit() "confirma" los cambios: sin esto pueden no quedar guardados.
        conn.commit()

    except sqlite3.Error as e:
        # sqlite3.Error es la clase base de TODOS los errores de SQLite.
        print(f"[Error BD] No se pudo inicializar la base de datos: {e}")
        # `raise` vuelve a lanzar el mismo error hacia arriba para que main()
        # sepa que no se pudo preparar la BD y detenga el programa.
        raise

    finally:
        # [PTO 1/3] `finally` se ejecuta SIEMPRE (haya error o no).
        # Es el lugar correcto para cerrar la conexión.
        if conn:
            conn.close()


# ==============================================================================
# ÍTEM 2: Validación de código y normalización de fechas  (3 puntos)
# ------------------------------------------------------------------------------
# El enunciado pide: validar_parametros(codigo, fecha_str) que:
#   1) pase el código a minúsculas y valide que sea uno de los soportados,
#   2) valide la fecha dd-mm-yyyy con datetime.strptime() y devuelva la tupla
#      (codigo_limpio, fecha_ddmmyyyy, fecha_iso), con fecha_iso = YYYY-MM-DD.
#
# Rúbrica:
#   [PTO 1/3] Validación de código
#   [PTO 2/3] Parseo estricto de fecha dd-mm-yyyy
#   [PTO 3/3] Conversión correcta a YYYY-MM-DD
#
# ¿Por qué dos formatos de fecha?
#   - La API se CONSULTA con dd-mm-yyyy  (ej: 23-09-2020).
#   - La API RESPONDE y la BD GUARDA yyyy-mm-dd (ej: 2020-09-23).
# ==============================================================================
def validar_codigo(codigo: str) -> str:
    """Normaliza a minúsculas y valida que el código esté soportado."""

    # strip() quita espacios al inicio y al final; lower() pasa a minúsculas.
    # Así "  UF " se transforma en "uf".
    codigo_limpio = codigo.strip().lower()

    # [PTO 1/3] Si el código NO está en el set de códigos válidos...
    if codigo_limpio not in CODIGOS_VALIDOS:
        # sorted() ordena alfabéticamente y ", ".join(...) los une en un solo texto.
        codigos_str = ", ".join(sorted(CODIGOS_VALIDOS))
        # `raise ValueError(...)` lanza un error con mensaje claro para el usuario.
        raise ValueError(
            f"Código '{codigo}' no válido. Códigos soportados: {codigos_str}"
        )
    return codigo_limpio


def validar_parametros(codigo: str, fecha_str: str) -> tuple[str, str, str]:
    """
    Valida el código y la fecha en formato estricto dd-mm-yyyy.
    Retorna: (codigo_limpio, fecha_ddmmyyyy, fecha_iso).
    """

    # PASO 1: validar el código (reutiliza la función de arriba).
    codigo_limpio = validar_codigo(codigo)

    # PASO 2: limpiar espacios de la fecha. Si quedara un espacio al final,
    # strptime fallaría con "unconverted data remains".
    fecha_limpia = fecha_str.strip()

    # [PTO 2/3] strptime(texto, formato) convierte un TEXTO en un objeto fecha.
    #   %d = día, %m = mes, %Y = año de 4 dígitos.
    # Si la fecha no existe (ej: 31-02-2020) o el texto no coincide con el
    # formato, lanza ValueError.
    try:
        fecha_dt = datetime.strptime(fecha_limpia, "%d-%m-%Y")
    except ValueError as e:
        # `from e` conserva el error original como "causa" (encadenamiento).
        raise ValueError(
            f"Fecha '{fecha_str}' inválida. Debe usar el formato dd-mm-yyyy (ej: 23-09-2020)."
        ) from e

    # Validación ESTRICTA: strptime acepta "5-3-2024" (sin ceros), pero la
    # prueba exige dos dígitos en día y mes. Se convierte la fecha de vuelta a
    # texto con strftime() y se compara con lo que escribió el usuario:
    #   "05-03-2024" -> vuelve "05-03-2024" -> iguales -> OK
    #   "5-3-2024"   -> vuelve "05-03-2024" -> distintos -> se rechaza
    if fecha_dt.strftime("%d-%m-%Y") != fecha_limpia:
        raise ValueError(
            f"Fecha '{fecha_str}' debe respetar estrictamente dd-mm-yyyy (ej: 05-03-2024)."
        )

    # [PTO 3/3] strftime(formato) convierte un objeto fecha en TEXTO.
    fecha_ddmmyyyy = fecha_dt.strftime("%d-%m-%Y")  # formato que pide la API en la URL
    fecha_iso = fecha_dt.strftime("%Y-%m-%d")       # formato en que responde la API y se guarda en SQLite

    # Devuelve una TUPLA con los 3 valores. Quien llama puede "desempaquetarla":
    #   codigo, f_api, f_iso = validar_parametros(...)
    return codigo_limpio, fecha_ddmmyyyy, fecha_iso


# ==============================================================================
# ÍTEM 3: Consulta local en SQLite  (3 puntos)
# ------------------------------------------------------------------------------
# El enunciado pide: buscar_en_bd(codigo, fecha_iso) con coincidencia exacta
# por codigo y fecha, consulta PARAMETRIZADA (?) y retorno de un diccionario
# o None si no existe.
#
# Rúbrica:
#   [PTO 1/3] Uso de consulta parametrizada ?
#   [PTO 2/3] Filtro correcto por codigo y fecha
#   [PTO 3/3] Retorno estructurado (dict) o None
# ==============================================================================
def buscar_en_bd(codigo: str, fecha_iso: str) -> dict | None:
    """Busca un indicador por código y fecha (YYYY-MM-DD) en SQLite."""
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)

        # row_factory = sqlite3.Row hace que cada fila se pueda leer POR NOMBRE
        # de columna (fila["valor"]) y no solo por posición (fila[4]).
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # [PTO 1/3] Los `?` son PARÁMETROS: SQLite los reemplaza por los valores
        # de la tupla del segundo argumento. Esto previene la INYECCIÓN SQL.
        # ERROR COMÚN: armar el SQL pegando variables con f-strings o "+"
        #   (ej: f"... WHERE codigo = '{codigo}'")  -> es vulnerable y quita punto.
        # [PTO 2/3] WHERE codigo = ? AND fecha = ?  -> coincidencia exacta por ambos.
        cursor.execute(
            """
            SELECT codigo, nombre, unidad_medida, fecha, valor
            FROM indicadores
            WHERE codigo = ? AND fecha = ?
            """,
            (codigo, fecha_iso),  # tupla con un valor por cada `?`, en el mismo orden
        )

        # fetchone() devuelve UNA fila, o None si no encontró ninguna.
        fila = cursor.fetchone()

        # [PTO 3/3] Retorno consistente: dict si existe, None si no.
        if fila:
            return dict(fila)   # convierte la fila (sqlite3.Row) en diccionario normal
        return None

    except sqlite3.Error as e:
        # Si falla la BD, el programa NO se cae: avisa y devuelve None.
        print(f"[Error BD] Fallo al consultar la base de datos: {e}")
        return None
    finally:
        if conn:
            conn.close()   # se cierra SIEMPRE, incluso si hubo return o error


# ==============================================================================
# ÍTEMS 4 y 5: Consumo de la API REST y parseo del JSON  (3 + 3 puntos)
# ------------------------------------------------------------------------------
# ÍTEM 4 pide: consultar_api(codigo, fecha_ddmmyyyy) con requests, cabeceras
# (User-Agent y Accept), timeout y raise_for_status().
#   [PTO 1/3] Construcción correcta de URL y método GET
#   [PTO 2/3] Uso de cabeceras y timeout
#   [PTO 3/3] Verificación de estado HTTP (raise_for_status())
#
# ÍTEM 5 pide: extraer nombre, unidad_medida, fecha y valor desde serie[0];
# si "serie" viene vacía [], retornar None SIN lanzar IndexError e informar
# al usuario.
#   [PTO 1/3] Extracción correcta de metadatos y serie[0]
#   [PTO 2/3] Validación de lista "serie" vacía sin caídas
#   [PTO 3/3] Retorno consistente
#
# Ejemplo de respuesta de la API (viene en el enunciado):
#   {
#     "version": "1.3.0",
#     "autor": "findic.cl",
#     "codigo": "uf",
#     "nombre": "Unidad de fomento (UF)",
#     "unidad_medida": "Pesos",
#     "serie": [ { "fecha": "2020-09-23", "valor": 28701.15 } ]
#   }
# Fíjate: codigo, nombre y unidad_medida están AFUERA de la lista;
#         fecha y valor están ADENTRO, dentro de serie[0].
# ==============================================================================
def consultar_api(codigo: str, fecha_ddmmyyyy: str) -> dict | None:
    """
    Consulta https://findic.cl/api/{codigo}/{dd-mm-yyyy}.
    Retorna un diccionario con los datos o None si no hay registro o falla la red.
    """

    # [PTO 1/3 Ítem 4] f-string: inserta variables dentro del texto.
    # Resultado de ejemplo: https://findic.cl/api/dolar/23-09-2020
    url = f"{BASE_URL}/{codigo}/{fecha_ddmmyyyy}"

    try:
        # `with` es un gestor de contexto: cierra la sesión automáticamente
        # al terminar el bloque (aunque ocurra un error).
        with requests.Session() as session:
            # [PTO 1/3 y 2/3 Ítem 4] GET con cabeceras y timeout.
            respuesta = session.get(url, headers=HEADERS, timeout=TIMEOUT)

            # [PTO 3/3 Ítem 4] Si el servidor respondió con error (404, 500...)
            # esta línea lanza una excepción (requests.HTTPError).
            respuesta.raise_for_status()

            # .json() convierte el texto de la respuesta en un diccionario Python.
            datos = respuesta.json()

    except requests.RequestException as e:
        # [Ítem 9] RequestException es la clase base de los errores de red:
        # sin internet, timeout, error HTTP, etc.
        print(f"[Error API] No se pudo conectar con findic.cl: {e}")
        return None
    except ValueError as e:
        # [Ítem 9] Se activa si el contenido no es un JSON válido.
        # NOTA: en versiones recientes de requests, el error de JSON inválido
        # también hereda de RequestException, así que podría atraparlo el
        # `except` de arriba. En ambos casos el programa no se cae.
        print(f"[Error JSON] La respuesta de la API no es un JSON válido: {e}")
        return None

    # [PTO 2/3 Ítem 5] datos.get("serie", []) devuelve la lista "serie", o una
    # lista vacía si la clave no existiera (así no ocurre KeyError).
    serie = datos.get("serie", [])

    # Una lista vacía cuenta como "falso" en Python, por eso `if not serie`
    # detecta el caso []. Esto ocurre p. ej. en fines de semana para el dólar,
    # o en días distintos al 01 para indicadores mensuales (UTM, IPC).
    # ERROR COMÚN: hacer serie[0] sin revisar antes -> IndexError (pierde puntos).
    if not serie:
        print(
            f"[Aviso] No existe registro para '{codigo}' en la fecha {fecha_ddmmyyyy} "
            "(posible fin de semana, feriado o día sin publicación)."
        )
        return None   # [PTO 3/3 Ítem 5] retorno consistente: None = "no hay dato"

    # [PTO 1/3 Ítem 5] Primer (y único) registro de la serie.
    primer_registro = serie[0]

    # Se arma un diccionario limpio con los 5 datos que guarda la tabla.
    # datos.get("clave", valor_por_defecto) evita errores si falta alguna clave.
    # float(...) asegura que el valor sea numérico (REAL en la BD).
    return {
        "codigo": datos.get("codigo", codigo),
        "nombre": datos.get("nombre", ""),
        "unidad_medida": datos.get("unidad_medida", ""),
        "fecha": primer_registro["fecha"],
        "valor": float(primer_registro["valor"]),
    }


# ==============================================================================
# ÍTEM 6: Persistencia de registros en SQLite  (3 puntos)
# ------------------------------------------------------------------------------
# El enunciado pide: guardar_en_bd(registro) con INSERT OR IGNORE (o
# ON CONFLICT DO NOTHING), parámetros ? y commit().
#
# Rúbrica:
#   [PTO 1/3] Sentencia INSERT parametrizada
#   [PTO 2/3] Manejo de conflictos/duplicados
#   [PTO 3/3] Confirmación con commit()
# ==============================================================================
def guardar_en_bd(registro: dict) -> bool:
    """Inserta un registro en SQLite ignorando duplicados por (codigo, fecha)."""
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
#Qué hace esa instrucción

# Se divide en tres partes:

# sql
# INSERT OR IGNORE INTO indicadores (codigo, nombre, unidad_medida, fecha, valor)
# VALUES (?, ?, ?, ?, ?)
# INSERT INTO indicadores (...) significa "agrega una fila nueva a la tabla indicadores" y dice en qué 5 columnas vas a poner datos.
# OR IGNORE significa "si esta fila choca con una regla (UNIQUE(codigo, fecha)), no hagas nada y no des error".
# VALUES (?, ?, ?, ?, ?) son los valores que se van a guardar, pero todavía no están escritos: cada ? es un espacio en blanco que se rellena después.
# ¿Qué son los ??

# Son marcadores de posición (placeholders). Piensa en un formulario con espacios en blanco:

# Código: ____ Nombre: ____ Unidad: ____ Fecha: ____ Valor: ____

# El SQL es el formulario vacío y los valores reales se entregan por separado, en una tupla:

# python
# cursor.execute(
#     "INSERT OR IGNORE INTO indicadores (codigo, nombre, unidad_medida, fecha, valor) VALUES (?, ?, ?, ?, ?)",
#     ("uf", "Unidad de fomento (UF)", "Pesos", "2020-09-23", 28701.15)
# )

# Se rellenan en orden, uno por uno:

# Columna	? número	Valor que le toca
# codigo	1º	"uf"
# nombre	2º	"Unidad de fomento (UF)"
# unidad_medida	3º	"Pesos"
# fecha	4º	"2020-09-23"
# valor	5º	28701.15

# Por eso la cantidad de ? debe ser igual a la cantidad de columnas y a la cantidad de valores en la tupla. Si pones 5 columnas, 5 ? y 4 valores, da error.

# ¿Por qué usar ? y no pegar los valores directo?

# Por seguridad. Esto se llama inyección SQL.

# Forma mala (con f-string):

# python
# sql = f"SELECT * FROM indicadores WHERE codigo = '{codigo}'"

# Si alguien escribe como código x'; DROP TABLE indicadores; --, ese texto se vuelve parte del comando SQL y podría borrarte la tabla.

# Forma buena (con ?):

# python
# cursor.execute("SELECT * FROM indicadores WHERE codigo = ?", (codigo,))

# SQLite trata lo que va en la tupla siempre como un dato, nunca como un comando. Aunque alguien escriba algo malicioso, solo se guarda o busca como texto.

# Esto es justo lo que la rúbrica premia: "Sentencia INSERT parametrizada (1 pt)".

# Cómo se ve en el código real
# python
# (
#     registro["codigo"],          # reemplaza el 1er ?
#     registro["nombre"],          # reemplaza el 2do ?
#     registro["unidad_medida"],   # reemplaza el 3er ?
#     registro["fecha"],           # reemplaza el 4to ?
#     registro["valor"],           # reemplaza el 5to ?
# ),
# Y el OR IGNORE

# Como la tabla tiene UNIQUE(codigo, fecha), no puede haber dos filas con el mismo código y fecha. Sin OR IGNORE, intentar guardar la UF del 23-09-2020 por segunda vez daría error y se caería el programa. Con OR IGNORE, SQLite lo salta en silencio, y después cursor.rowcount vale 0 en vez de 1, que es como el código se entera de que era un duplicado.

# Para recordar en la prueba: ? = espacio en blanco que se rellena con la tupla, en orden, para evitar inyección SQL.

#¿Seguimos con otra parte? Por ejemplo rowcount, la tupla de un solo elemento (codigo,) o el try/except/finally.
        # [PTO 1/3] INSERT con 5 `?` (uno por columna) y una tupla con los 5 valores.
        # [PTO 2/3] OR IGNORE: si ya existe una fila con el mismo (codigo, fecha)
        # -> choca con UNIQUE -> SQLite la ignora en silencio, sin lanzar error.
        # (Nota: la columna `id` no se incluye porque se autogenera.)
        cursor.execute(
            """
            INSERT OR IGNORE INTO indicadores (codigo, nombre, unidad_medida, fecha, valor)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                registro["codigo"],
                registro["nombre"],
                registro["unidad_medida"],
                registro["fecha"],
                registro["valor"],
            ),
        )

        # [PTO 3/3] Confirma la transacción. Sin commit(), el INSERT se pierde.
        conn.commit()

        # rowcount = cuántas filas se insertaron realmente:
        #   1 -> se insertó (era nuevo)   |   0 -> se ignoró (ya existía)
        # Por eso `> 0` devuelve True si se guardó algo y False si no.
        return cursor.rowcount > 0

    except sqlite3.Error as e:
        print(f"[Error BD] No se pudo guardar el registro: {e}")
        return False
    finally:
        if conn:
            conn.close()


# ==============================================================================
# ÍTEM 7: Flujo principal Cache-Aside (BD primero, luego API)  (3 puntos)
# ------------------------------------------------------------------------------
# El enunciado pide: obtener_indicador(codigo, fecha_str) que:
#   1) valide entradas (Ítem 2),
#   2) consulte primero SQLite (Ítem 3) y, si existe, retorne con
#      "origen": "Base de Datos",
#   3) si no existe, consulte la API (Ítems 4 y 5), guarde en SQLite (Ítem 6)
#      y retorne con "origen": "API REST".
#
# Rúbrica:
#   [PTO 1/3] Consulta previa a la BD
#   [PTO 2/3] Llamada a la API SOLO si no existe en la BD
#   [PTO 3/3] Guardado automático e indicación clara del origen
#
# Diagrama:
#   validar -> ¿está en la BD?
#                |-- SÍ -> devolver (origen = "Base de Datos")
#                |-- NO -> consultar API
#                           |-- hay dato -> guardar en BD y devolver (origen = "API REST")
#                           |-- no hay   -> devolver None
# ==============================================================================
def obtener_indicador(codigo: str, fecha_str: str) -> dict | None:
    """
    Ejecuta el patrón Cache-Aside:
    1. Valida parámetros.
    2. Busca primero en SQLite.
    3. Si no existe, consulta la API, guarda en SQLite y retorna con el origen.
    """

    # PASO 1: validar. Desempaqueta la tupla de 3 valores.
    # Si algo es inválido, validar_parametros lanza ValueError: se atrapa aquí,
    # se informa y se devuelve None (el programa NO se cae).
    try:
        codigo_limpio, fecha_ddmmyyyy, fecha_iso = validar_parametros(codigo, fecha_str)
    except ValueError as e:
        print(f"[Error Validación] {e}")
        return None

    # PASO 2 [PTO 1/3]: consultar PRIMERO la base de datos local (el "caché").
    registro_bd = buscar_en_bd(codigo_limpio, fecha_iso)
    if registro_bd:
        registro_bd["origen"] = "Base de Datos"   # [PTO 3/3] se agrega la clave "origen"
        return registro_bd                        # return temprano: la API ni se toca

    # PASO 3 [PTO 2/3]: solo se llega aquí si NO estaba en la BD.
    registro_api = consultar_api(codigo_limpio, fecha_ddmmyyyy)
    if registro_api:
        guardar_en_bd(registro_api)               # [PTO 3/3] guardado automático
        registro_api["origen"] = "API REST"       # [PTO 3/3] origen claro
        return registro_api

    # Si la API tampoco tenía dato (o falló), se devuelve None.
    return None


# ==============================================================================
# ÍTEM 8: Carga del último mes de un indicador  (3 puntos)
# ------------------------------------------------------------------------------
# El enunciado pide: cargar_ultimo_mes(codigo) que consuma
# https://findic.cl/api/{codigo} (últimos 31 registros) y guarde TODOS los de
# la lista "serie" en UNA SOLA transacción, sin duplicar los existentes e
# indicando cuántos registros nuevos se insertaron.
#
# Rúbrica:
#   [PTO 1/3] Consumo correcto del endpoint de serie mensual
#   [PTO 2/3] Inserción masiva/iterativa dentro de una transacción
#   [PTO 3/3] Conteo real de registros insertados sin duplicar
# ==============================================================================
def cargar_ultimo_mes(codigo: str) -> int:
    """
    Consume https://findic.cl/api/{codigo} e inserta todos los registros
    en una única transacción. Retorna la cantidad de registros nuevos insertados.
    """

    # PASO 1: validar el código. Retorna 0 (cero registros) si es inválido.
    try:
        codigo_limpio = validar_codigo(codigo)
    except ValueError as e:
        print(f"[Error Validación] {e}")
        return 0

    # PASO 2 [PTO 1/3]: URL SIN fecha -> la API devuelve los últimos 31 registros.
    url = f"{BASE_URL}/{codigo_limpio}"

    # PASO 3: pedir los datos a la API (igual que en consultar_api).
    try:
        with requests.Session() as session:
            respuesta = session.get(url, headers=HEADERS, timeout=TIMEOUT)
            respuesta.raise_for_status()
            datos = respuesta.json()
    except requests.RequestException as e:
        print(f"[Error API] No se pudo obtener la serie mensual: {e}")
        return 0
    except ValueError as e:
        print(f"[Error JSON] Respuesta inválida de la API: {e}")
        return 0

    # PASO 4: sacar la lista de registros; si viene vacía, no hay nada que guardar.
    serie = datos.get("serie", [])
    if not serie:
        print(f"[Aviso] La API no devolvió registros para '{codigo_limpio}'.")
        return 0

    # nombre y unidad_medida son iguales para TODOS los registros de la serie,
    # por eso se leen una sola vez, fuera del ciclo.
    nombre = datos.get("nombre", "")
    unidad_medida = datos.get("unidad_medida", "")

    conn = None
    nuevos_insertados = 0   # contador de filas realmente nuevas
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()

        # PASO 5 [PTO 2/3]: recorrer los registros e insertarlos UNO A UNO,
        # pero SIN hacer commit() entre medio: todo queda dentro de la MISMA
        # transacción (se confirma o se deshace en bloque).
        for item in serie:
            cursor.execute(
                """
                INSERT OR IGNORE INTO indicadores (codigo, nombre, unidad_medida, fecha, valor)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    codigo_limpio,
                    nombre,
                    unidad_medida,
                    item["fecha"],
                    float(item["valor"]),
                ),
            )
            # [PTO 3/3] rowcount vale 1 si se insertó y 0 si se ignoró por
            # duplicado. Al sumarlo en cada vuelta se cuentan SOLO los nuevos.
            nuevos_insertados += cursor.rowcount

        # PASO 6: UN solo commit(), fuera del for. Ventajas: es más rápido y,
        # si algo falla a la mitad, no queda la carga "a medias".
        # ERROR COMÚN: poner commit() dentro del for -> ya no es una única
        # transacción y pierdes el punto.
        conn.commit()

        print(
            f"[Éxito] Se procesaron {len(serie)} registros de '{codigo_limpio}'. "
            f"Nuevos insertados en BD: {nuevos_insertados}."
        )
        return nuevos_insertados

    except sqlite3.Error as e:
        # rollback() DESHACE todo lo hecho desde el último commit.
        if conn:
            conn.rollback()
        print(f"[Error BD] Fallo durante la carga masiva: {e}")
        return 0
    finally:
        if conn:
            conn.close()


# ==============================================================================
# ÍTEM 10 (parte de reporte): Historial y estadísticas desde SQLite
# ------------------------------------------------------------------------------
# El enunciado pide (opción 3 del menú): ver el historial guardado en SQLite
# ordenado por fecha DESCENDENTE y mostrar además el valor MÍNIMO, MÁXIMO y
# PROMEDIO calculados mediante consulta SQL (MIN, MAX, AVG).
#
# Rúbrica (esta función cubre 2 de los 3 puntos del ítem 10):
#   [PTO 2/3] Listado ordenado desde SQLite
#   [PTO 3/3] Cálculo estadístico mediante funciones de agregación SQL
# ==============================================================================
def ver_historial_y_estadisticas(codigo: str) -> None:
    """Muestra el historial ordenado por fecha descendente y estadísticas SQL."""
    try:
        codigo_limpio = validar_codigo(codigo)
    except ValueError as e:
        print(f"[Error Validación] {e}")
        return

    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row   # filas accesibles por nombre de columna
        cursor = conn.cursor()

        # CONSULTA 1 [PTO 2/3]: todos los registros del indicador.
        # ORDER BY fecha DESC -> del más reciente al más antiguo.
        # (Funciona bien porque el formato YYYY-MM-DD ordena igual como texto
        #  que como fecha; con dd-mm-yyyy el orden saldría mal.)
        # (codigo_limpio,) lleva coma: una tupla de UN elemento la necesita.
        cursor.execute(
            """
            SELECT fecha, valor, nombre, unidad_medida
            FROM indicadores
            WHERE codigo = ?
            ORDER BY fecha DESC
            """,
            (codigo_limpio,),
        )
        registros = cursor.fetchall()   # fetchall() devuelve una LISTA con todas las filas

        # Si la lista está vacía, no hay nada que mostrar.
        if not registros:
            print(f"[Aviso] No hay registros almacenados en SQLite para '{codigo_limpio}'.")
            return

        # CONSULTA 2 [PTO 3/3]: estadísticas calculadas POR SQL, no con Python.
        #   COUNT(*) = cantidad de filas   MIN = mínimo   MAX = máximo
        #   AVG = promedio                 AS = ponerle nombre a cada resultado
        # ERROR COMÚN: calcular min/max/promedio recorriendo la lista en
        # Python: la prueba exige explícitamente funciones de agregación SQL.
        cursor.execute(
            """
            SELECT COUNT(*) AS total, MIN(valor) AS minimo, MAX(valor) AS maximo, AVG(valor) AS promedio
            FROM indicadores
            WHERE codigo = ?
            """,
            (codigo_limpio,),
        )
        stats = cursor.fetchone()   # esta consulta devuelve UNA sola fila

        # nombre y unidad son iguales en todas las filas; se toman de la primera.
        nombre = registros[0]["nombre"]
        unidad = registros[0]["unidad_medida"]

        # --- Impresión del reporte ---
        # Formatos dentro de las llaves de un f-string:
        #   :<14   alinea a la IZQUIERDA en un ancho de 14 caracteres
        #   :>15   alinea a la DERECHA en un ancho de 15 caracteres
        #   :,.2f  número con separador de miles y 2 decimales
        print(f"\n--- Historial en SQLite: {nombre} ({codigo_limpio}) ---")
        print(f"Unidad de medida: {unidad}")
        print(f"{'Fecha':<14} | {'Valor':>15}")
        print("-" * 32)   # "-" * 32 repite el guion 32 veces (una línea separadora)
        for fila in registros:
            print(f"{fila['fecha']:<14} | {fila['valor']:>15,.2f}")

        print("-" * 32)
        print(f"Registros guardados : {stats['total']}")
        print(f"Valor Mínimo (MIN)  : {stats['minimo']:,.2f}")
        print(f"Valor Máximo (MAX)  : {stats['maximo']:,.2f}")
        print(f"Promedio (AVG)      : {stats['promedio']:,.2f}")

    except sqlite3.Error as e:
        print(f"[Error BD] No se pudo generar el reporte: {e}")
    finally:
        if conn:
            conn.close()


# ==============================================================================
# ÍTEM 10: Menú interactivo CLI  (3 puntos)
# ------------------------------------------------------------------------------
# El enunciado pide: menú en consola con ciclo while y al menos 4 opciones:
#   1. Consultar indicador por fecha (obtener_indicador)
#   2. Precargar últimos 31 días de un indicador (cargar_ultimo_mes)
#   3. Ver historial en SQLite (con MIN, MAX, AVG)
#   4. Salir
#
# Rúbrica:
#   [PTO 1/3] Menú funcional con validación de opciones   <- esta sección
#   [PTO 2/3] Listado ordenado desde SQLite               <- ver_historial...
#   [PTO 3/3] Cálculo con funciones de agregación SQL     <- ver_historial...
# ==============================================================================
def mostrar_menu() -> None:
    """Solo imprime las opciones en pantalla (no lee nada ni decide nada)."""
    print("\n==============================================")
    print("  SISTEMA DE INDICADORES ECONÓMICOS (CHILE)")
    print("==============================================")
    print("1. Consultar indicador por fecha (Cache-Aside)")
    print("2. Precargar últimos 31 días de un indicador")
    print("3. Ver historial guardado y estadísticas (SQL)")
    print("4. Salir")
    print("----------------------------------------------")


def main() -> None:
    """Punto de entrada: prepara la BD y repite el menú hasta que se elija salir."""

    # PASO 1: crear la BD/tabla. Si falla (ej: sin permisos de escritura),
    # no tiene sentido continuar: se avisa y se termina con `return`.
    try:
        inicializar_bd()
    except sqlite3.Error:
        print("No se puede iniciar la aplicación sin acceso a la base de datos.")
        return

    # PASO 2: ciclo infinito. Solo termina con `break` (opción 4).
    while True:
        mostrar_menu()

        # input() siempre devuelve TEXTO; strip() quita espacios sobrantes.
        opcion = input("Seleccione una opción (1-4): ").strip()

        # if / elif / else: se ejecuta solo UNA de las ramas.
        if opcion == "1":
            print(f"Códigos válidos: {', '.join(sorted(CODIGOS_VALIDOS))}")
            codigo = input("Ingrese el código del indicador (ej: uf, dolar): ")
            fecha = input("Ingrese la fecha (dd-mm-yyyy, ej: 23-09-2020): ")

            # La validación y los errores los maneja obtener_indicador.
            resultado = obtener_indicador(codigo, fecha)

            # Si devolvió un dict (no None), se muestra el resultado.
            if resultado:
                print("\n--- Resultado de la Consulta ---")
                print(f"Indicador : {resultado['nombre']} ({resultado['codigo']})")
                print(f"Fecha     : {resultado['fecha']}")
                print(f"Valor     : {resultado['valor']:,.2f} {resultado['unidad_medida']}")
                print(f"Origen    : {resultado['origen']}")   # "Base de Datos" o "API REST"

        elif opcion == "2":
            print(f"Códigos válidos: {', '.join(sorted(CODIGOS_VALIDOS))}")
            codigo = input("Ingrese el código del indicador a precargar: ")
            cargar_ultimo_mes(codigo)

        elif opcion == "3":
            print(f"Códigos válidos: {', '.join(sorted(CODIGOS_VALIDOS))}")
            codigo = input("Ingrese el código del indicador para ver historial: ")
            ver_historial_y_estadisticas(codigo)

        elif opcion == "4":
            print("Saliendo del sistema. ¡Hasta pronto!")
            break   # rompe el while True y termina main()

        else:
            # [PTO 1/3] Validación de opciones: cualquier otra cosa se rechaza
            # y el ciclo vuelve a mostrar el menú.
            print("[Error] Opción inválida. Por favor ingrese un número del 1 al 4.")


# Esta condición hace que main() se ejecute SOLO si corres este archivo
# directamente (python indicadores_anotado.py). Si otro archivo hiciera
# `import indicadores_anotado`, NO se lanzaría el menú automáticamente.
if __name__ == "__main__":
    main()


# ==============================================================================
# ÍTEM 9: Manejo robusto de errores y excepciones  (3 puntos)
# ------------------------------------------------------------------------------
# No es una función: es una forma de escribir TODAS las anteriores. Los puntos
# se ganan en estos lugares del código:
#
#   [PTO 1/3] Captura específica de errores de red:
#             `except requests.RequestException` en consultar_api() y
#             cargar_ultimo_mes().
#   [PTO 2/3] Captura de sqlite3.Error y ValueError:
#             `except sqlite3.Error` en TODAS las funciones que usan la BD;
#             `except ValueError` al validar código/fecha y al leer el JSON.
#   [PTO 3/3] Garantía de cierre de conexión:
#             bloque `finally: if conn: conn.close()` en cada función de BD,
#             y `with requests.Session() as session` para la sesión HTTP.
#
# Idea general: ante internet caído, fecha mal escrita o error de la BD, el
# programa muestra un mensaje claro y SIGUE funcionando; no se cierra con un
# error rojo (traceback).
# ==============================================================================


# ==============================================================================
# CHECKLIST DE REPASO RÁPIDO (léelo antes de la prueba)
# ------------------------------------------------------------------------------
#  1. inicializar_bd:   connect -> cursor -> CREATE TABLE IF NOT EXISTS
#                       (PK AUTOINCREMENT + UNIQUE) -> commit -> close en finally
#  2. validar_*:        strip().lower() + `in` CODIGOS_VALIDOS; strptime con
#                       "%d-%m-%Y"; strftime para obtener "%Y-%m-%d"; retorna tupla
#  3. buscar_en_bd:     SELECT ... WHERE codigo = ? AND fecha = ?; fetchone;
#                       dict(fila) o None
#  4. consultar_api:    URL con f-string; session.get(headers, timeout);
#                       raise_for_status(); .json()
#  5. serie vacía:      `if not serie: ... return None` ANTES de usar serie[0]
#  6. guardar_en_bd:    INSERT OR IGNORE con `?`; commit(); rowcount > 0
#  7. obtener_indicador: validar -> BD -> (si no está) API -> guardar -> origen
#  8. cargar_ultimo_mes: URL sin fecha; for + INSERT OR IGNORE; sumar rowcount;
#                       UN commit() fuera del for; rollback() si falla
#  9. errores:          RequestException + sqlite3.Error + ValueError + finally
# 10. menú:             while True + input + if/elif/else + break;
#                       ORDER BY fecha DESC; COUNT/MIN/MAX/AVG en SQL
#
# PREGUNTAS TIPO PRUEBA
#  - ¿Para qué sirve UNIQUE(codigo, fecha)?
#        Para impedir dos filas con el mismo código y fecha (sin duplicados).
#  - ¿Por qué usar `?` y no f-strings en el SQL?
#        Para prevenir inyección SQL: los valores se envían separados del SQL.
#  - ¿Qué pasa si se hace serie[0] y la lista está vacía?
#        IndexError: por eso se revisa `if not serie` primero.
#  - ¿Qué es Cache-Aside?
#        Mirar primero el almacenamiento local; si el dato no está, ir a la
#        fuente externa, guardarlo localmente y devolverlo.
#  - ¿Por qué un solo commit() en la carga masiva?
#        Para que sea una única transacción: más rápida y "todo o nada".
#  - ¿Qué hace `finally`?
#        Se ejecuta siempre; se usa para cerrar la conexión aunque haya error.
#  - ¿Por qué el formato ISO (YYYY-MM-DD) para guardar fechas?
#        Es el formato en que responde la API y ordena bien como texto.
# ==============================================================================
