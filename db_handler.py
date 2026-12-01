"""Persistencia relacional con SQLite para la red de transporte.

Nombre Completo: Abraham Dominguez Valdez
Título: Proyecto 4 - Persistencia relacional con SQLite y buenas prácticas
Fecha: 01/12/2026
Materia: Programación III
Profesor: Diego Alberto Ayala Vazquez

Descripción:
    Único módulo del proyecto que usa sqlite3 y pandas. Crea la base de
    datos normalizada (tablas nodos y conexiones), registra conexiones
    nuevas con consultas parametrizadas (?) y lee los tramos con un JOIN
    para reconstruir el grafo en memoria.

    Los errores de sqlite3 se traducen a excepciones propias para que
    app.py pueda avisar al usuario sin importar sqlite3:

    - BaseNoDisponibleError: no se pudo abrir o escribir la base.
    - BaseCorruptaError: el archivo no es una base de datos válida.
    - ConexionDuplicadaError: el tramo ya estaba registrado.
    - DatoInvalidoError (ValueError): el dato no pasó la validación.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import List, Optional, Tuple

import pandas as pd

from grafos import Grafo, validar_peso

RUTA_DB: Path = Path(__file__).resolve().parent / "nodos.db"

ESQUEMA_SQL: str = """
CREATE TABLE IF NOT EXISTS nodos (
    id_nodo INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre  TEXT NOT NULL UNIQUE COLLATE NOCASE
            CHECK (length(trim(nombre)) > 0)
);

CREATE TABLE IF NOT EXISTS conexiones (
    id_conexion INTEGER PRIMARY KEY AUTOINCREMENT,
    id_origen   INTEGER NOT NULL,
    id_destino  INTEGER NOT NULL,
    peso        REAL NOT NULL CHECK (peso > 0),
    dirigida    INTEGER NOT NULL DEFAULT 0 CHECK (dirigida IN (0, 1)),
    FOREIGN KEY (id_origen) REFERENCES nodos (id_nodo),
    FOREIGN KEY (id_destino) REFERENCES nodos (id_nodo),
    CHECK (id_origen <> id_destino),
    UNIQUE (id_origen, id_destino)
);
"""

CONSULTA_JOIN: str = """
SELECT o.nombre AS origen,
       d.nombre AS destino,
       c.peso AS peso,
       c.dirigida AS dirigida
FROM conexiones AS c
JOIN nodos AS o ON o.id_nodo = c.id_origen
JOIN nodos AS d ON d.id_nodo = c.id_destino
ORDER BY c.id_conexion
"""

# (origen, destino, minutos, un_solo_sentido): la red de ejemplo que venía
# en nodos.csv; solo se usa para crear nodos.db la primera vez.
DATOS_PRUEBA: List[Tuple[str, str, float, bool]] = [
    ("Centro", "Plaza", 4, False),
    ("Centro", "Mercado", 2, False),
    ("Mercado", "Plaza", 1, False),
    ("Mercado", "Terminal", 7, False),
    ("Plaza", "Terminal", 5, False),
    ("Plaza", "Hospital", 8, False),
    ("Terminal", "Hospital", 3, False),
    ("Terminal", "Aeropuerto", 6, False),
    ("Hospital", "Aeropuerto", 2, False),
    ("Casa", "Terminal", 12, True),
]


class ErrorBaseDatos(Exception):
    """Clase base de los errores de la base de datos."""


class BaseNoDisponibleError(ErrorBaseDatos):
    """No se pudo abrir la base o escribir en ella."""


class BaseCorruptaError(ErrorBaseDatos):
    """El archivo existe pero no es una base de datos válida."""


class ConexionDuplicadaError(ErrorBaseDatos):
    """El tramo (origen, destino) ya está registrado."""


class DatoInvalidoError(ValueError):
    """El dato capturado no cumple las reglas del sistema."""


def _conectar(ruta: Path) -> sqlite3.Connection:
    """Abre la base y activa las llaves foráneas (apagadas por defecto)."""
    conexion = sqlite3.connect(ruta)
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


def _limpiar_nombre(texto: str, etiqueta: str) -> str:
    """Quita espacios sobrantes y exige que el nombre no esté vacío.

    Raises:
        DatoInvalidoError: si el nombre queda vacío.
    """
    limpio = texto.strip()
    if not limpio:
        raise DatoInvalidoError(
            f"El nombre de la estación {etiqueta} no puede estar vacío."
        )
    return limpio


def _buscar_id_nodo(
    conexion: sqlite3.Connection, nombre: str
) -> Optional[int]:
    """Devuelve el id de una estación o None si todavía no existe."""
    fila = conexion.execute(
        "SELECT id_nodo FROM nodos WHERE nombre = ?", (nombre,)
    ).fetchone()
    return None if fila is None else int(fila[0])


def _obtener_id_nodo(conexion: sqlite3.Connection, nombre: str) -> int:
    """Devuelve el id de la estación; la crea en nodos si no existía."""
    id_nodo = _buscar_id_nodo(conexion, nombre)
    if id_nodo is None:
        conexion.execute("INSERT INTO nodos (nombre) VALUES (?)", (nombre,))
        id_nodo = _buscar_id_nodo(conexion, nombre)
    if id_nodo is None:
        raise DatoInvalidoError(f"No se pudo registrar '{nombre}'.")
    return id_nodo


def _insertar_tramo(
    conexion: sqlite3.Connection,
    origen: str,
    destino: str,
    peso: float,
    dirigida: bool,
) -> None:
    """Inserta el tramo usando la conexión abierta (sin hacer commit)."""
    id_origen = _obtener_id_nodo(conexion, origen)
    id_destino = _obtener_id_nodo(conexion, destino)
    conexion.execute(
        "INSERT INTO conexiones (id_origen, id_destino, peso, dirigida) "
        "VALUES (?, ?, ?, ?)",
        (id_origen, id_destino, peso, int(dirigida)),
    )


def inicializar_bd(ruta: Path = RUTA_DB) -> None:
    """Crea las tablas si faltan; si la base es nueva, carga datos de prueba.

    Raises:
        BaseNoDisponibleError: si no se puede abrir o escribir la base.
        BaseCorruptaError: si el archivo no es una base de datos SQLite.
    """
    try:
        es_nueva = not ruta.exists() or ruta.stat().st_size == 0
        with closing(_conectar(ruta)) as conexion:
            conexion.executescript(ESQUEMA_SQL)
            if es_nueva:
                with conexion:
                    for origen, destino, peso, dirigida in DATOS_PRUEBA:
                        _insertar_tramo(
                            conexion, origen, destino, peso, dirigida
                        )
    except (sqlite3.OperationalError, OSError) as error:
        raise BaseNoDisponibleError(
            f"No se pudo abrir {ruta.name}: {error}"
        ) from error
    except sqlite3.DatabaseError as error:
        raise BaseCorruptaError(
            f"{ruta.name} no es una base de datos válida: {error}"
        ) from error


def insertar_conexion(
    origen: str,
    destino: str,
    peso: float,
    dirigida: bool,
    ruta: Path = RUTA_DB,
) -> None:
    """Valida y guarda un tramo nuevo; crea las estaciones que falten.

    Las estaciones y el tramo se guardan en una sola transacción: si algo
    falla no queda nada a medias.

    Raises:
        ValueError: nombre vacío, estaciones iguales o peso no válido
            (cero, negativo, NaN o infinito). Los dos primeros casos se
            lanzan como DatoInvalidoError, que es un ValueError.
        ConexionDuplicadaError: si ese tramo ya existía.
        BaseNoDisponibleError: si no se pudo escribir en la base.
        BaseCorruptaError: si el archivo no es una base de datos SQLite.
    """
    origen = _limpiar_nombre(origen, "origen")
    destino = _limpiar_nombre(destino, "destino")
    if origen.casefold() == destino.casefold():
        raise DatoInvalidoError("El origen y el destino deben ser distintos.")
    validar_peso(peso)

    try:
        with closing(_conectar(ruta)) as conexion:
            with conexion:
                _insertar_tramo(conexion, origen, destino, peso, dirigida)
    except sqlite3.IntegrityError as error:
        if "UNIQUE" in str(error):
            raise ConexionDuplicadaError(
                f"Ya existe el tramo {origen} → {destino}."
            ) from error
        raise DatoInvalidoError(
            f"La base de datos rechazó el registro: {error}"
        ) from error
    except sqlite3.OperationalError as error:
        raise BaseNoDisponibleError(
            f"No se pudo guardar en {ruta.name}: {error}"
        ) from error
    except sqlite3.DatabaseError as error:
        raise BaseCorruptaError(
            f"{ruta.name} no es una base de datos válida: {error}"
        ) from error


def consultar_conexiones(ruta: Path = RUTA_DB) -> pd.DataFrame:
    """Lee todos los tramos con un JOIN y los devuelve como DataFrame.

    Columnas: origen, destino, peso, dirigida (0 = dos sentidos, 1 = uno).

    Raises:
        BaseNoDisponibleError: si no se puede leer la base.
        BaseCorruptaError: si el archivo no es una base de datos SQLite.
    """
    try:
        with closing(_conectar(ruta)) as conexion:
            cursor = conexion.execute(CONSULTA_JOIN)
            columnas = [campo[0] for campo in cursor.description]
            return pd.DataFrame(cursor.fetchall(), columns=columnas)
    except sqlite3.OperationalError as error:
        raise BaseNoDisponibleError(
            f"No se pudo leer {ruta.name}: {error}"
        ) from error
    except sqlite3.DatabaseError as error:
        raise BaseCorruptaError(
            f"{ruta.name} no es una base de datos válida: {error}"
        ) from error


def construir_grafo(tabla: pd.DataFrame) -> Grafo:
    """Arma el Grafo en memoria a partir de la tabla del JOIN.

    Raises:
        ValueError: si algún peso guardado en la base no es válido.
    """
    grafo = Grafo()
    for fila in tabla.itertuples(index=False):
        grafo.agregar_arista(
            str(fila.origen),
            str(fila.destino),
            float(fila.peso),
            bool(fila.dirigida),
        )
    return grafo


def formatear_tabla(tabla: pd.DataFrame) -> pd.DataFrame:
    """Devuelve la tabla con los nombres de columna que ve el usuario."""
    sentidos = {1: "Un sentido", 0: "Dos sentidos"}
    return pd.DataFrame(
        {
            "Origen": tabla["origen"],
            "Destino": tabla["destino"],
            "Minutos": tabla["peso"],
            "Sentido": tabla["dirigida"].map(sentidos),
        }
    )


def cargar_red(ruta: Path = RUTA_DB) -> Tuple[Grafo, pd.DataFrame]:
    """Consulta la base una vez y devuelve (grafo, tabla_para_mostrar).

    Raises:
        BaseNoDisponibleError: si no se puede leer la base.
        BaseCorruptaError: si el archivo no es una base de datos SQLite.
        ValueError: si algún peso guardado en la base no es válido.
    """
    tabla = consultar_conexiones(ruta)
    return construir_grafo(tabla), formatear_tabla(tabla)
