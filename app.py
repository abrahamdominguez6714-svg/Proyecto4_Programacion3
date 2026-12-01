"""Interfaz web en Streamlit de la red de transporte con Dijkstra.

Nombre Completo: Abraham Dominguez Valdez
Título: Proyecto 4 - Persistencia relacional con SQLite y buenas prácticas
Fecha: 01/12/2026
Materia: Programación III
Profesor: Diego Alberto Ayala Vazquez

Descripción:
    Pantalla del sistema. Aquí solo hay interfaz: todo lo que toca la base
    de datos vive en db_handler.py y el algoritmo en grafos.py.

    Flujo: al abrir la página se consulta la base una sola vez y el grafo
    y la tabla se guardan en st.session_state. Cada vez que se registra una
    conexión nueva se vuelve a consultar la base para que la memoria quede
    igual que los datos guardados. Los selectores de Dijkstra se llenan con
    las estaciones que ya están en ese grafo.

Ejecución:
    streamlit run app.py
"""

from __future__ import annotations

from typing import Dict, List, Union

import streamlit as st

import db_handler


def sincronizar_estado() -> bool:
    """Lee la base (con JOIN) y actualiza el grafo y la tabla en RAM.

    Returns:
        True si la memoria quedó sincronizada; False si hubo un error
        (el aviso ya se mostró en pantalla).
    """
    try:
        grafo, tabla = db_handler.cargar_red()
    except db_handler.BaseNoDisponibleError as error:
        st.error(f"No se pudo leer la base de datos. {error}")
        return False
    except db_handler.BaseCorruptaError as error:
        st.error(f"La base de datos está dañada. {error}")
        return False
    except ValueError as error:
        st.error(f"Hay un dato inválido guardado en la base. {error}")
        return False
    st.session_state["grafo"] = grafo
    st.session_state["tabla"] = tabla
    return True


def inicializar_estado() -> None:
    """Crea la base si hace falta y carga la red una sola vez por sesión."""
    if "grafo" in st.session_state:
        return
    try:
        db_handler.inicializar_bd()
    except db_handler.BaseNoDisponibleError as error:
        st.error(f"No se pudo abrir la base de datos. {error}")
        st.stop()
    except db_handler.BaseCorruptaError as error:
        st.error(f"La base de datos está dañada. {error}")
        st.stop()
    if not sincronizar_estado():
        st.stop()


def registrar_conexion(
    origen: str, destino: str, peso: float, un_sentido: bool
) -> None:
    """Valida lo capturado, lo guarda en la base y sincroniza la memoria."""
    origen = origen.strip()
    destino = destino.strip()
    if not origen or not destino:
        st.warning("Escribe el nombre de las dos estaciones.")
        return
    if origen.casefold() == destino.casefold():
        st.warning("El origen y el destino deben ser distintos.")
        return

    try:
        db_handler.insertar_conexion(origen, destino, peso, un_sentido)
    except ValueError as error:
        st.warning(f"Dato no válido. {error}")
        return
    except db_handler.ConexionDuplicadaError as error:
        st.warning(str(error))
        return
    except db_handler.BaseNoDisponibleError as error:
        st.error(str(error))
        return
    except db_handler.BaseCorruptaError as error:
        st.error(str(error))
        return

    # La base ya tiene el dato nuevo: se refresca el grafo en st.session_state
    if sincronizar_estado():
        st.success(f"Conexión guardada: {origen} → {destino} ({peso:g} min).")


def calcular_ruta(origen: str, destino: str) -> None:
    """Ejecuta Dijkstra sobre el grafo en memoria y muestra el resultado."""
    if origen == destino:
        st.warning("Elige una estación de origen y otra de destino.")
        return
    costo, ruta = st.session_state["grafo"].dijkstra(origen, destino)
    if not ruta:
        st.warning(f"No existe una ruta posible entre {origen} y {destino}.")
        return

    col_costo, col_tramos = st.columns(2)
    with col_costo:
        st.metric("Costo total mínimo", f"{costo:g} min")
    with col_tramos:
        st.metric("Tramos del recorrido", len(ruta) - 1)
    st.success("Recorrido: " + " → ".join(ruta))


def catalogo_estaciones() -> List[Dict[str, Union[str, int]]]:
    """Arma la lista de estaciones con sus conexiones salientes."""
    adyacencia = st.session_state["grafo"].adyacencia
    return [
        {"Estación": nombre, "Conexiones salientes": len(aristas)}
        for nombre, aristas in sorted(
            adyacencia.items(), key=lambda par: par[0].casefold()
        )
    ]


def mostrar_visor() -> None:
    """Pestaña con los tramos guardados en la base."""
    st.header("Red actual")
    tabla = st.session_state["tabla"]
    if len(tabla) == 0:
        st.info("La red está vacía. Agrega conexiones en la pestaña Registro.")
        return
    st.subheader("Conexiones guardadas")
    st.caption("Datos de nodos.db, leídos con un JOIN de nodos y conexiones.")
    st.dataframe(tabla, hide_index=True, width="stretch")
    with st.expander("Catálogo de estaciones"):
        st.dataframe(catalogo_estaciones(), hide_index=True, width="stretch")


def mostrar_registro() -> None:
    """Pestaña para registrar nuevas conexiones."""
    st.header("Registrar una conexión")
    st.caption(
        "Si escribes una estación que no existe, se agrega al catálogo."
    )
    with st.form("form_conexion"):
        col_origen, col_destino = st.columns(2)
        with col_origen:
            origen = st.text_input("Estación origen")
        with col_destino:
            destino = st.text_input("Estación destino")
        peso = st.number_input(
            "Minutos de viaje", min_value=0.1, value=5.0, step=0.5
        )
        un_sentido = st.checkbox("Es de un solo sentido")
        enviado = st.form_submit_button("Guardar conexión")
    if enviado:
        registrar_conexion(origen, destino, float(peso), un_sentido)


def mostrar_calculador() -> None:
    """Pestaña para calcular la ruta más corta con selectores."""
    st.header("Ruta más corta (Dijkstra)")
    nombres = sorted(st.session_state["grafo"].nodos, key=str.casefold)
    if len(nombres) < 2:
        st.info("Se necesitan al menos dos estaciones para calcular rutas.")
        return
    with st.form("form_ruta"):
        col_origen, col_destino = st.columns(2)
        with col_origen:
            origen = st.selectbox("Estación origen", nombres)
        with col_destino:
            destino = st.selectbox(
                "Estación destino", nombres, index=len(nombres) - 1
            )
        enviado = st.form_submit_button("Calcular ruta")
    if enviado:
        calcular_ruta(origen, destino)


def mostrar_barra_lateral() -> None:
    """Barra lateral con datos generales de la red."""
    st.sidebar.title("Red de transporte")
    st.sidebar.caption("Programación III · Proyecto 4")
    st.sidebar.metric("Estaciones", len(st.session_state["grafo"].nodos))
    st.sidebar.metric("Conexiones", len(st.session_state["tabla"]))


def main() -> None:
    """Arma la página completa."""
    st.set_page_config(page_title="Red de transporte", page_icon="🚇")
    inicializar_estado()
    st.title("Red de transporte con Dijkstra")

    tab_visor, tab_registro, tab_ruta = st.tabs(
        ["Visor de red", "Registro", "Calculador"]
    )
    # Se procesa primero el registro para que las demás pestañas
    # ya vean los datos nuevos
    with tab_registro:
        mostrar_registro()
    with tab_visor:
        mostrar_visor()
    with tab_ruta:
        mostrar_calculador()
    mostrar_barra_lateral()


main()
