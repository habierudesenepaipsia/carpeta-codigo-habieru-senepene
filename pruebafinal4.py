import sqlite3
from datetime import datetime, timedelta


class SistemaTrueque:
    def __init__(self, db_path: str = "trueque.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._crear_tablas()

    def _crear_tablas(self) -> None:
        script = """
        CREATE TABLE IF NOT EXISTS objetos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT NOT NULL UNIQUE,
            dueno_nombre TEXT NOT NULL,
            contacto TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            categoria TEXT NOT NULL DEFAULT 'general',
            valor_aproximado REAL NOT NULL CHECK (valor_aproximado >= 0),
            estado TEXT NOT NULL DEFAULT 'disponible'
                CHECK (estado IN ('disponible', 'intercambiado', 'retirado')),
            fecha_ingreso TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS preferencias_trueque (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            objeto_id INTEGER NOT NULL,
            preferencia TEXT NOT NULL,
            prioridad INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (objeto_id) REFERENCES objetos(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS historial_interesados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_interesado TEXT NOT NULL,
            contacto TEXT NOT NULL,
            objeto_buscado TEXT NOT NULL,
            objeto_ofrecido TEXT,
            fecha_registro TEXT NOT NULL,
            contactado INTEGER NOT NULL DEFAULT 0 CHECK (contactado IN (0, 1)),
            observaciones TEXT
        );

        CREATE TABLE IF NOT EXISTS trueques (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            objeto_a_id INTEGER NOT NULL,
            objeto_b_id INTEGER NOT NULL,
            fecha_trueque TEXT NOT NULL,
            acuerdo TEXT,
            CHECK (objeto_a_id != objeto_b_id),
            FOREIGN KEY (objeto_a_id) REFERENCES objetos(id),
            FOREIGN KEY (objeto_b_id) REFERENCES objetos(id)
        );

        CREATE TABLE IF NOT EXISTS ofertas_antiguedad (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            objeto_antiguo_id INTEGER NOT NULL,
            objeto_objetivo_id INTEGER,
            detalle_oferta TEXT NOT NULL,
            fecha_oferta TEXT NOT NULL,
            estado_oferta TEXT NOT NULL DEFAULT 'pendiente'
                CHECK (estado_oferta IN ('pendiente', 'aceptada', 'rechazada')),
            FOREIGN KEY (objeto_antiguo_id) REFERENCES objetos(id) ON DELETE CASCADE,
            FOREIGN KEY (objeto_objetivo_id) REFERENCES objetos(id) ON DELETE SET NULL
        );
        """
        with self.conn:
            self.conn.executescript(script)


    def registrar_objeto(
        self,
        codigo: str,
        dueno_nombre: str,
        contacto: str,
        descripcion: str,
        valor_aproximado: float,
        preferencias: list[str],
        categoria: str = "general",
        fecha_ingreso: str | None = None,
    ) -> int:
        prefs_limpias = [p.strip() for p in preferencias if p and p.strip()]
        if len(prefs_limpias) < 3:
            raise ValueError(
                "Cada objeto debe tener al menos 3 preferencias de trueque."
            )

        fecha_str = fecha_ingreso or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with self.conn:
            cursor = self.conn.execute(
                """
                INSERT INTO objetos (
                    codigo, dueno_nombre, contacto, descripcion,
                    categoria, valor_aproximado, estado, fecha_ingreso
                )
                VALUES (?, ?, ?, ?, ?, ?, 'disponible', ?)
                """,
                (
                    codigo.strip(),
                    dueno_nombre.strip(),
                    contacto.strip(),
                    descripcion.strip(),
                    categoria.strip().lower(),
                    float(valor_aproximado),
                    fecha_str,
                ),
            )
            objeto_id = cursor.lastrowid

            for idx, pref in enumerate(prefs_limpias, start=1):
                self.conn.execute(
                    """
                    INSERT INTO preferencias_trueque (objeto_id, preferencia, prioridad)
                    VALUES (?, ?, ?)
                    """,
                    (objeto_id, pref.lower(), idx),
                )

        return objeto_id

    def registrar_interesado_historico(
        self,
        nombre_interesado: str,
        contacto: str,
        objeto_buscado: str,
        objeto_ofrecido: str | None = None,
        fecha_registro: str | None = None,
        observaciones: str | None = None,
    ) -> int:
        fecha_str = fecha_registro or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO historial_interesados (
                    nombre_interesado, contacto, objeto_buscado,
                    objeto_ofrecido, fecha_registro, observaciones
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    nombre_interesado.strip(),
                    contacto.strip(),
                    objeto_buscado.strip().lower(),
                    objeto_ofrecido.strip().lower() if objeto_ofrecido else None,
                    fecha_str,
                    observaciones,
                ),
            )
            return cur.lastrowid

    def validar_producto_existe(self, termino_busqueda: str) -> list[sqlite3.Row]:
        patron = f"%{termino_busqueda.strip().lower()}%"
        cur = self.conn.execute(
            """
            SELECT id, codigo, descripcion, categoria, valor_aproximado,
                   estado, dueno_nombre, contacto, fecha_ingreso
            FROM objetos
            WHERE LOWER(codigo) LIKE ?
               OR LOWER(descripcion) LIKE ?
               OR LOWER(categoria) LIKE ?
            ORDER BY estado ASC, fecha_ingreso DESC
            """,
            (patron, patron, patron),
        )
        return cur.fetchall()

    def buscar_potenciales_trueques(self, objeto_id: int) -> list[sqlite3.Row]:
        cur = self.conn.execute(
            """
            SELECT DISTINCT o.id, o.codigo, o.descripcion, o.valor_aproximado,
                   o.dueno_nombre, o.contacto, pt.preferencia, pt.prioridad
            FROM preferencias_trueque pt
            JOIN objetos o ON o.estado = 'disponible'
                AND o.id != pt.objeto_id
                AND (
                    LOWER(o.descripcion) LIKE '%' || LOWER(pt.preferencia) || '%'
                    OR LOWER(o.categoria) LIKE '%' || LOWER(pt.preferencia) || '%'
                )
            WHERE pt.objeto_id = ?
            ORDER BY pt.prioridad ASC, o.id ASC
            """,
            (objeto_id,),
        )
        return cur.fetchall()

    def buscar_en_historico_y_duenos(
        self, termino: str
    ) -> tuple[list[sqlite3.Row], list[sqlite3.Row]]:
        patron = f"%{termino.strip().lower()}%"

        cur_hist = self.conn.execute(
            """
            SELECT *
            FROM historial_interesados
            WHERE LOWER(objeto_buscado) LIKE ?
               OR LOWER(COALESCE(objeto_ofrecido, '')) LIKE ?
            ORDER BY fecha_registro DESC
            """,
            (patron, patron),
        )

        cur_duenos = self.conn.execute(
            """
            SELECT id, codigo, dueno_nombre, contacto, descripcion, estado, fecha_ingreso
            FROM objetos
            WHERE LOWER(descripcion) LIKE ?
               OR LOWER(categoria) LIKE ?
            ORDER BY fecha_ingreso DESC
            """,
            (patron, patron),
        )

        return cur_hist.fetchall(), cur_duenos.fetchall()

    def realizar_trueque(
        self, objeto_a_id: int, objeto_b_id: int, acuerdo: str = ""
    ) -> int:
        if objeto_a_id == objeto_b_id:
            raise ValueError("No se puede intercambiar un objeto consigo mismo.")

        fecha_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with self.conn:
            obj_a = self.conn.execute(
                "SELECT id, estado FROM objetos WHERE id = ?", (objeto_a_id,)
            ).fetchone()
            obj_b = self.conn.execute(
                "SELECT id, estado FROM objetos WHERE id = ?", (objeto_b_id,)
            ).fetchone()

            if not obj_a or not obj_b:
                raise ValueError("Uno o ambos objetos no existen en el sistema.")
            if obj_a["estado"] != "disponible" or obj_b["estado"] != "disponible":
                raise ValueError("Ambos objetos deben estar en estado 'disponible'.")

            cur = self.conn.execute(
                """
                INSERT INTO trueques (objeto_a_id, objeto_b_id, fecha_trueque, acuerdo)
                VALUES (?, ?, ?, ?)
                """,
                (objeto_a_id, objeto_b_id, fecha_str, acuerdo.strip()),
            )

            self.conn.execute(
                "UPDATE objetos SET estado = 'intercambiado' WHERE id IN (?, ?)",
                (objeto_a_id, objeto_b_id),
            )

            return cur.lastrowid

    def informe_disponibles(self) -> list[sqlite3.Row]:
        cur = self.conn.execute(
            """
            SELECT o.id, o.codigo, o.descripcion, o.categoria,
                   o.valor_aproximado, o.dueno_nombre, o.contacto, o.fecha_ingreso,
                   GROUP_CONCAT(pt.preferencia, ' | ') AS preferencias
            FROM objetos o
            LEFT JOIN preferencias_trueque pt ON pt.objeto_id = o.id
            WHERE o.estado = 'disponible'
            GROUP BY o.id
            ORDER BY o.fecha_ingreso ASC
            """
        )
        return cur.fetchall()

    def consultar_articulos_antiguos(self, dias_minimos: int = 30) -> list[dict]:
        limite = (datetime.now() - timedelta(days=dias_minimos)).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        cur = self.conn.execute(
            """
            SELECT id, codigo, descripcion, categoria, valor_aproximado,
                   dueno_nombre, contacto, fecha_ingreso
            FROM objetos
            WHERE estado = 'disponible'
              AND fecha_ingreso <= ?
            ORDER BY fecha_ingreso ASC
            """,
            (limite,),
        )
        ahora = datetime.now()
        resultados = []
        for fila in cur.fetchall():
            fecha_ing = datetime.strptime(fila["fecha_ingreso"], "%Y-%m-%d %H:%M:%S")
            dias_en_bodega = (ahora - fecha_ing).days
            item = dict(fila)
            item["dias_en_bodega"] = dias_en_bodega
            resultados.append(item)
        return resultados

    def crear_oferta_antiguedad(
        self,
        objeto_antiguo_id: int,
        detalle_oferta: str,
        objeto_objetivo_id: int | None = None,
    ) -> int:
        fecha_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.conn:
            obj = self.conn.execute(
                "SELECT id, estado FROM objetos WHERE id = ?", (objeto_antiguo_id,)
            ).fetchone()
            if not obj or obj["estado"] != "disponible":
                raise ValueError("El objeto antiguo debe existir y estar disponible.")

            cur = self.conn.execute(
                """
                INSERT INTO ofertas_antiguedad (
                    objeto_antiguo_id, objeto_objetivo_id, detalle_oferta, fecha_oferta
                )
                VALUES (?, ?, ?, ?)
                """,
                (objeto_antiguo_id, objeto_objetivo_id, detalle_oferta.strip(), fecha_str),
            )
            return cur.lastrowid

    def valorizacion_bodega(self) -> dict:
        resumen = self.conn.execute(
            """
            SELECT
                COUNT(*) AS total_disponibles,
                COALESCE(SUM(valor_aproximado), 0) AS valor_total,
                COALESCE(AVG(valor_aproximado), 0) AS valor_promedio,
                COALESCE(MIN(valor_aproximado), 0) AS valor_minimo,
                COALESCE(MAX(valor_aproximado), 0) AS valor_maximo
            FROM objetos
            WHERE estado = 'disponible'
            """
        ).fetchone()

        por_categoria = self.conn.execute(
            """
            SELECT
                categoria,
                COUNT(*) AS cantidad,
                COALESCE(SUM(valor_aproximado), 0) AS subtotal
            FROM objetos
            WHERE estado = 'disponible'
            GROUP BY categoria
            ORDER BY subtotal DESC
            """
        ).fetchall()

        return {
            "resumen": dict(resumen),
            "por_categoria": [dict(row) for row in por_categoria],
        }

    def listar_trueques_realizados(self) -> list[sqlite3.Row]:
        cur = self.conn.execute(
            """
            SELECT t.id, t.fecha_trueque, t.acuerdo,
                   oa.codigo AS codigo_a, oa.descripcion AS desc_a, oa.dueno_nombre AS dueno_a,
                   ob.codigo AS codigo_b, ob.descripcion AS desc_b, ob.dueno_nombre AS dueno_b
            FROM trueques t
            JOIN objetos oa ON oa.id = t.objeto_a_id
            JOIN objetos ob ON ob.id = t.objeto_b_id
            ORDER BY t.fecha_trueque DESC
            """
        )
        return cur.fetchall()

    def cerrar(self) -> None:
        self.conn.close()

def cargar_datos_ejemplo(sistema: SistemaTrueque) -> None:
    hace_45_dias = (datetime.now() - timedelta(days=45)).strftime("%Y-%m-%d %H:%M:%S")
    hace_5_dias = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S")

    ejemplos = [
        (
            "OBJ-001",
            "Camila Rojas",
            "+56 9 8111 2233",
            "Bicicleta montaña aro 29 freno disco",
            180000,
            ["consola", "notebook", "herramientas"],
            "deportes",
            hace_45_dias,
        ),
        (
            "OBJ-002",
            "Matías Soto",
            "+56 9 8444 5566",
            "Consola videojuegos con 2 controles",
            175000,
            ["bicicleta", "guitarra", "monitor"],
            "electronica",
            hace_5_dias,
        ),
        (
            "OBJ-003",
            "Pedro Muñoz",
            "+56 9 8777 8899",
            "Taladro inalámbrico 18V con batería",
            65000,
            ["sierra", "multimetro", "linterna"],
            "herramientas",
            hace_45_dias,
        ),
    ]

    for datos in ejemplos:
        try:
            sistema.registrar_objeto(*datos)
        except sqlite3.IntegrityError:
            pass

    sistema.registrar_interesado_historico(
        nombre_interesado="Valentina Pérez",
        contacto="valentina@correo.cl",
        objeto_buscado="cámara fotográfica",
        objeto_ofrecido="lente 50mm",
        observaciones="Dejó consulta cuando no había cámaras en bodega.",
    )


def _leer_entero(mensaje: str, permitir_vacio: bool = False) -> int | None:
    while True:
        valor = input(mensaje).strip()
        if permitir_vacio and valor == "":
            return None
        try:
            return int(valor)
        except ValueError:
            print("Por favor, ingresa un número entero válido.")


def _leer_flotante(mensaje: str) -> float:
    while True:
        valor = input(mensaje).strip().replace(",", ".")
        try:
            num = float(valor)
            if num < 0:
                print("El valor no puede ser negativo.")
                continue
            return num
        except ValueError:
            print("Por favor, ingresa un número válido.")


def menu_interactivo(db_path: str = "trueque.db") -> None:
    sistema = SistemaTrueque(db_path)

    while True:
        print("\n" + "=" * 52)
        print("           SISTEMA DE GESTIÓN - TRUEQUE")
        print("=" * 52)
        print("1. Registrar objeto (mínimo 3 preferencias)")
        print("2. Registrar interesado histórico / consulta sin stock")
        print("3. Validar si existe un producto en bodega")
        print("4. Buscar potenciales trueques para un objeto")
        print("5. Buscar en histórico y dueños previos/actuales")
        print("6. Realizar trueque entre dos objetos")
        print("7. Informe de artículos disponibles")
        print("8. Consultar artículos antiguos y crear oferta")
        print("9. Valorización de la bodega")
        print("10. Listar trueques realizados")
        print("11. Cargar datos de ejemplo")
        print("0. Salir")
        print("=" * 52)

        opcion = input("Selecciona una opción: ").strip()

        try:
            if opcion == "1":
                codigo = input("Código identificador (ej. OBJ-004): ").strip()
                dueno = input("Nombre del dueño: ").strip()
                contacto = input("Contacto (teléfono/correo): ").strip()
                descripcion = input("Descripción del objeto: ").strip()
                categoria = input("Categoría [general]: ").strip() or "general"
                valor = _leer_flotante("Valor aproximado: ")

                print("Ingresa al menos 3 preferencias de trueque (deja vacío para terminar tras la 3ra):")
                preferencias: list[str] = []
                while True:
                    pref = input(f"  Preferencia #{len(preferencias) + 1}: ").strip()
                    if pref:
                        preferencias.append(pref)
                    elif len(preferencias) >= 3:
                        break
                    else:
                        print(f"  Faltan {3 - len(preferencias)} preferencia(s) como mínimo.")

                obj_id = sistema.registrar_objeto(
                    codigo=codigo,
                    dueno_nombre=dueno,
                    contacto=contacto,
                    descripcion=descripcion,
                    valor_aproximado=valor,
                    preferencias=preferencias,
                    categoria=categoria,
                )
                print(f"Objeto registrado correctamente con ID #{obj_id}.")

            elif opcion == "2":
                nombre = input("Nombre del interesado: ").strip()
                contacto = input("Contacto: ").strip()
                buscado = input("Objeto que busca: ").strip()
                ofrecido = input("Objeto que ofrece para cambiar (opcional): ").strip() or None
                obs = input("Observaciones (opcional): ").strip() or None
                reg_id = sistema.registrar_interesado_historico(
                    nombre_interesado=nombre,
                    contacto=contacto,
                    objeto_buscado=buscado,
                    objeto_ofrecido=ofrecido,
                    observaciones=obs,
                )
                print(f"Interesado histórico registrado con ID #{reg_id}.")

            elif opcion == "3":
                termino = input("Buscar por código, descripción o categoría: ").strip()
                filas = sistema.validar_producto_existe(termino)
                if not filas:
                    print("No se encontraron objetos que coincidan con la búsqueda.")
                else:
                    for f in filas:
                        print(
                            f"- [ID {f['id']}] {f['codigo']} | {f['descripcion']} | "
                            f"Estado: {f['estado']} | Valor: ${f['valor_aproximado']:,.0f} | "
                            f"Dueño: {f['dueno_nombre']} ({f['contacto']})"
                        )

            elif opcion == "4":
                obj_id = _leer_entero("ID del objeto a evaluar: ")
                assert obj_id is not None
                matches = sistema.buscar_potenciales_trueques(obj_id)
                if not matches:
                    print("No se encontraron coincidencias disponibles para ese objeto.")
                else:
                    for m in matches:
                        print(
                            f"- Coincide con preferencia '{m['preferencia']}' (prioridad {m['prioridad']}): "
                            f"[ID {m['id']}] {m['codigo']} - {m['descripcion']} "
                            f"(${m['valor_aproximado']:,.0f}) | Dueño: {m['dueno_nombre']} ({m['contacto']})"
                        )

            elif opcion == "5":
                termino = input("Producto igual o similar a buscar en historial/dueños: ").strip()
                hist, duenos = sistema.buscar_en_historico_y_duenos(termino)
                print("\n--- Historial de interesados ---")
                if not hist:
                    print("Sin registros en historial.")
                for h in hist:
                    print(
                        f"- {h['nombre_interesado']} ({h['contacto']}) | "
                        f"Buscaba: {h['objeto_buscado']} | Ofrecía: {h['objeto_ofrecido'] or 'N/A'}"
                    )

                print("\n--- Dueños actuales/previos con producto coincidente ---")
                if not duenos:
                    print("Sin coincidencias en objetos.")
                for d in duenos:
                    print(
                        f"- {d['dueno_nombre']} ({d['contacto']}) | "
                        f"[{d['codigo']}] {d['descripcion']} | Estado: {d['estado']}"
                    )

            elif opcion == "6":
                id_a = _leer_entero("ID del primer objeto (disponible): ")
                id_b = _leer_entero("ID del segundo objeto (disponible): ")
                assert id_a is not None and id_b is not None
                acuerdo = input("Acuerdo o notas del intercambio: ").strip()
                t_id = sistema.realizar_trueque(id_a, id_b, acuerdo)
                print(f"Trueque concretado exitosamente con ID #{t_id}.")

            elif opcion == "7":
                disponibles = sistema.informe_disponibles()
                if not disponibles:
                    print("No hay artículos disponibles en bodega.")
                else:
                    print("\n--- Artículos disponibles ---")
                    for d in disponibles:
                        print(
                            f"- [ID {d['id']}] {d['codigo']} | {d['descripcion']} | "
                            f"Cat: {d['categoria']} | Valor: ${d['valor_aproximado']:,.0f} | "
                            f"Ingreso: {d['fecha_ingreso']} | Prefs: {d['preferencias'] or 'Sin prefs'}"
                        )

            elif opcion == "8":
                dias = _leer_entero("Días mínimos en bodega [30]: ", permitir_vacio=True)
                dias_min = dias if dias is not None else 30
                antiguos = sistema.consultar_articulos_antiguos(dias_min)
                if not antiguos:
                    print(f"No hay artículos disponibles con {dias_min} o más días.")
                else:
                    print(f"\n--- Artículos con {dias_min}+ días ---")
                    for art in antiguos:
                        print(
                            f"- [ID {art['id']}] {art['codigo']} | {art['descripcion']} | "
                            f"{art['dias_en_bodega']} días | Valor: ${art['valor_aproximado']:,.0f}"
                        )

                    crear = input("¿Deseas registrar una oferta para un artículo antiguo? (s/n): ").strip().lower()
                    if crear == "s":
                        obj_ant_id = _leer_entero("ID del artículo antiguo: ")
                        obj_obj_id = _leer_entero(
                            "ID del objeto objetivo para oferta (opcional, Enter para omitir): ",
                            permitir_vacio=True,
                        )
                        detalle = input("Detalle de la oferta: ").strip()
                        assert obj_ant_id is not None
                        of_id = sistema.crear_oferta_antiguedad(obj_ant_id, detalle, obj_obj_id)
                        print(f"Oferta registrada con ID #{of_id}.")

            elif opcion == "9":
                val = sistema.valorizacion_bodega()
                r = val["resumen"]
                print("\n--- Valorización de bodega (disponibles) ---")
                print(f"Total disponibles : {r['total_disponibles']}")
                print(f"Valor total       : ${r['valor_total']:,.0f}")
                print(f"Valor promedio    : ${r['valor_promedio']:,.0f}")
                print(f"Valor mínimo      : ${r['valor_minimo']:,.0f}")
                print(f"Valor máximo      : ${r['valor_maximo']:,.0f}")
                if val["por_categoria"]:
                    print("\nPor categoría:")
                    for cat in val["por_categoria"]:
                        print(
                            f"  - {cat['categoria']}: {cat['cantidad']} art. | "
                            f"Subtotal: ${cat['subtotal']:,.0f}"
                        )

            elif opcion == "10":
                trueques = sistema.listar_trueques_realizados()
                if not trueques:
                    print("Aún no hay trueques registrados.")
                else:
                    print("\n--- Trueques realizados ---")
                    for t in trueques:
                        print(
                            f"- [Trueque #{t['id']}] {t['fecha_trueque']}: "
                            f"{t['codigo_a']} ({t['desc_a']} - {t['dueno_a']}) <-> "
                            f"{t['codigo_b']} ({t['desc_b']} - {t['dueno_b']}) | "
                            f"Acuerdo: {t['acuerdo'] or 'N/A'}"
                        )

            elif opcion == "11":
                cargar_datos_ejemplo(sistema)
                print("Datos de ejemplo cargados (si no existían previamente).")

            elif opcion == "0":
                print("Cerrando sistema. ¡Hasta luego!")
                break

            else:
                print("Opción no válida. Intenta nuevamente.")

        except (ValueError, sqlite3.Error) as exc:
            print(f"Error: {exc}")

    sistema.cerrar()


if __name__ == "__main__":
    menu_interactivo()