import sqlite3
from datetime import datetime, timedelta


class SistemaTrueque:
    def __init__(self, db_path: str = "trueque.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._crear_tablas()
        self._cargar_datos_iniciales()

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

        CREATE TABLE IF NOT EXISTS ofertas_listadas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            objeto_id INTEGER,
            ofertante_nombre TEXT NOT NULL,
            contacto TEXT NOT NULL,
            producto_ofertado TEXT NOT NULL,
            busca_a_cambio TEXT NOT NULL,
            valor_referencia REAL NOT NULL DEFAULT 0 CHECK (valor_referencia >= 0),
            detalle_oferta TEXT NOT NULL,
            fecha_oferta TEXT NOT NULL,
            estado_oferta TEXT NOT NULL DEFAULT 'activa'
                CHECK (estado_oferta IN ('activa', 'aceptada', 'cerrada')),
            FOREIGN KEY (objeto_id) REFERENCES objetos(id) ON DELETE SET NULL
        );
        """
        with self.conn:
            self.conn.executescript(script)

    def _cargar_datos_iniciales(self) -> None:
        total = self.conn.execute("SELECT COUNT(*) AS total FROM objetos").fetchone()["total"]
        if total > 0:
            return

        hace_45_dias = (datetime.now() - timedelta(days=45)).strftime("%Y-%m-%d %H:%M:%S")
        hace_5_dias = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S")
        hace_12_dias = (datetime.now() - timedelta(days=12)).strftime("%Y-%m-%d %H:%M:%S")

        objetos_iniciales = [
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
                hace_12_dias,
            ),
        ]

        for datos in objetos_iniciales:
            self.registrar_objeto(*datos)

        self.listar_oferta(
            ofertante_nombre="Valentina Pérez",
            contacto="valentina@correo.cl",
            producto_ofertado="Lente fotográfico 50mm f/1.8",
            busca_a_cambio="cámara fotográfica o trípode",
            valor_referencia=95000,
            detalle_oferta="Lente en excelente estado con tapas originales.",
            objeto_id=None,
        )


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


    def consultar_stock(self) -> list[sqlite3.Row]:
        cur = self.conn.execute(
            """
            SELECT o.id, o.codigo, o.descripcion, o.categoria,
                   o.valor_aproximado, o.dueno_nombre, o.contacto, o.fecha_ingreso,
                   GROUP_CONCAT(pt.preferencia, ' | ') AS preferencias
            FROM objetos o
            LEFT JOIN preferencias_trueque pt ON pt.objeto_id = o.id
            WHERE o.estado = 'disponible'
            GROUP BY o.id
            ORDER BY o.id ASC
            """
        )
        return cur.fetchall()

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
            ORDER BY estado ASC, id ASC
            """,
            (patron, patron, patron),
        )
        return cur.fetchall()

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

    def listar_oferta(
        self,
        ofertante_nombre: str,
        contacto: str,
        producto_ofertado: str,
        busca_a_cambio: str,
        valor_referencia: float,
        detalle_oferta: str,
        objeto_id: int | None = None,
    ) -> int:
        fecha_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.conn:
            if objeto_id is not None:
                obj = self.conn.execute(
                    "SELECT id FROM objetos WHERE id = ?", (objeto_id,)
                ).fetchone()
                if not obj:
                    raise ValueError(f"No existe un objeto con ID #{objeto_id}.")

            cur = self.conn.execute(
                """
                INSERT INTO ofertas_listadas (
                    objeto_id, ofertante_nombre, contacto, producto_ofertado,
                    busca_a_cambio, valor_referencia, detalle_oferta, fecha_oferta
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    objeto_id,
                    ofertante_nombre.strip(),
                    contacto.strip(),
                    producto_ofertado.strip(),
                    busca_a_cambio.strip(),
                    float(valor_referencia),
                    detalle_oferta.strip(),
                    fecha_str,
                ),
            )
            return cur.lastrowid

    def revisar_ofertas(self, filtro: str = "") -> list[sqlite3.Row]:
        termino = filtro.strip().lower()
        if termino:
            patron = f"%{termino}%"
            cur = self.conn.execute(
                """
                SELECT ol.*, o.codigo AS codigo_objeto, o.descripcion AS desc_objeto
                FROM ofertas_listadas ol
                LEFT JOIN objetos o ON o.id = ol.objeto_id
                WHERE LOWER(ol.producto_ofertado) LIKE ?
                   OR LOWER(ol.busca_a_cambio) LIKE ?
                   OR LOWER(ol.detalle_oferta) LIKE ?
                   OR LOWER(ol.ofertante_nombre) LIKE ?
                   OR LOWER(COALESCE(o.codigo, '')) LIKE ?
                   OR LOWER(COALESCE(o.descripcion, '')) LIKE ?
                ORDER BY ol.fecha_oferta DESC, ol.id DESC
                """,
                (patron, patron, patron, patron, patron, patron),
            )
        else:
            cur = self.conn.execute(
                """
                SELECT ol.*, o.codigo AS codigo_objeto, o.descripcion AS desc_objeto
                FROM ofertas_listadas ol
                LEFT JOIN objetos o ON o.id = ol.objeto_id
                ORDER BY ol.fecha_oferta DESC, ol.id DESC
                """
            )
        return cur.fetchall()

    def cerrar(self) -> None:
        self.conn.close()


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
        print("1. Registrar objeto")
        print("2. Consultar stock")
        print("3. Validar si existe producto en bodega")
        print("4. Realizar trueque entre 2 objetos")
        print("5. Valorización de bodega")
        print("6. Listar oferta")
        print("7. Revisar ofertas")
        print("0. Salir")
        print("=" * 52)

        opcion = input("Selecciona una opción: ").strip()

        try:
            if opcion == "1":
                codigo = input("Código identificador (ej. OBJ-004): ").strip()
                dueno = input("Nombre del dueño: ").strip()
                contacto = input("Contacto: ").strip()
                descripcion = input("Descripción del objeto: ").strip()
                categoria = input("Categoría [general]: ").strip() or "general"
                valor = _leer_flotante("Valor aproximado: ")

                print("Ingresa al menos 3 preferencias de trueque (Enter vacío tras la 3ra para finalizar):")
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
                print(f"Objeto registrado con ID #{obj_id}.")

            elif opcion == "2":
                stock = sistema.consultar_stock()
                if not stock:
                    print("No hay productos disponibles en stock.")
                else:
                    print("\n--- Stock disponible en bodega ---")
                    for item in stock:
                        print(
                            f"- [ID {item['id']}] {item['codigo']} | {item['descripcion']} | "
                            f"Cat: {item['categoria']} | Valor: ${item['valor_aproximado']:,.0f} | "
                            f"Dueño: {item['dueno_nombre']} ({item['contacto']}) | "
                            f"Prefs: {item['preferencias'] or 'N/A'}"
                        )

            elif opcion == "3":
                termino = input("Producto o código a validar en bodega: ").strip()
                encontrados = sistema.validar_producto_existe(termino)
                if not encontrados:
                    print("No existe ningún producto que coincida con la búsqueda.")
                else:
                    print(f"\nSe encontraron {len(encontrados)} registro(s):")
                    for f in encontrados:
                        print(
                            f"- [ID {f['id']}] {f['codigo']} | {f['descripcion']} | "
                            f"Estado: {f['estado']} | Valor: ${f['valor_aproximado']:,.0f} | "
                            f"Dueño: {f['dueno_nombre']} ({f['contacto']})"
                        )

            elif opcion == "4":
                id_a = _leer_entero("ID del primer objeto: ")
                id_b = _leer_entero("ID del segundo objeto: ")
                assert id_a is not None and id_b is not None
                acuerdo = input("Acuerdo o notas del trueque: ").strip()
                t_id = sistema.realizar_trueque(id_a, id_b, acuerdo)
                print(f"Trueque realizado correctamente (ID #{t_id}). Ambos objetos pasaron a 'intercambiado'.")

            elif opcion == "5":
                val = sistema.valorizacion_bodega()
                r = val["resumen"]
                print("\n--- Valorización de bodega ---")
                print(f"Productos disponibles : {r['total_disponibles']}")
                print(f"Valor total           : ${r['valor_total']:,.0f}")
                print(f"Valor promedio        : ${r['valor_promedio']:,.0f}")
                print(f"Valor mínimo          : ${r['valor_minimo']:,.0f}")
                print(f"Valor máximo          : ${r['valor_maximo']:,.0f}")
                if val["por_categoria"]:
                    print("\nDesglose por categoría:")
                    for cat in val["por_categoria"]:
                        print(
                            f"  - {cat['categoria']}: {cat['cantidad']} art. | "
                            f"Subtotal: ${cat['subtotal']:,.0f}"
                        )

            elif opcion == "6":
                ofertante = input("Nombre del ofertante: ").strip()
                contacto = input("Contacto: ").strip()
                producto_ofertado = input("Producto ofertado: ").strip()
                busca_a_cambio = input("¿Qué busca a cambio?: ").strip()
                valor_ref = _leer_flotante("Valor de referencia: ")
                detalle = input("Detalle de la oferta: ").strip()
                obj_id = _leer_entero(
                    "ID de objeto asociado en bodega (opcional, Enter para omitir): ",
                    permitir_vacio=True,
                )
                of_id = sistema.listar_oferta(
                    ofertante_nombre=ofertante,
                    contacto=contacto,
                    producto_ofertado=producto_ofertado,
                    busca_a_cambio=busca_a_cambio,
                    valor_referencia=valor_ref,
                    detalle_oferta=detalle,
                    objeto_id=obj_id,
                )
                print(f"Oferta guardada en la base de datos con ID #{of_id}.")

            elif opcion == "7":
                filtro = input("Buscar/filtrar ofertas (deja vacío para ver todas): ").strip()
                ofertas = sistema.revisar_ofertas(filtro)
                if not ofertas:
                    print("No se encontraron ofertas registradas con ese criterio.")
                else:
                    print("\n--- Ofertas registradas ---")
                    for of in ofertas:
                        ref_obj = (
                            f" | Objeto bodega: [{of['codigo_objeto']}] {of['desc_objeto']}"
                            if of["codigo_objeto"]
                            else ""
                        )
                        print(
                            f"- [Oferta #{of['id']}] ({of['estado_oferta']}) {of['producto_ofertado']} "
                            f"(${of['valor_referencia']:,.0f}) -> Busca: {of['busca_a_cambio']}\n"
                            f"  Ofertante: {of['ofertante_nombre']} ({of['contacto']}) | "
                            f"Fecha: {of['fecha_oferta']}{ref_obj}\n"
                            f"  Detalle: {of['detalle_oferta']}"
                        )

            elif opcion == "0":
                print("Saliendo del sistema...")
                break

            else:
                print("Opción inválida. Selecciona un número del menú.")

        except (ValueError, sqlite3.Error) as exc:
            print(f"Error: {exc}")

    sistema.cerrar()


if __name__ == "__main__":
    menu_interactivo()