# Red de transporte con Dijkstra y SQLite

Proyecto 4 de **Programación III** (Unidad 4) — Abraham Dominguez Valdez.

## ¿De qué trata el programa?

Es una página web donde se puede armar una red de transporte (estaciones
conectadas entre sí, con los minutos que tarda cada tramo) y preguntar cuál
es el camino más rápido entre dos estaciones.

En los proyectos anteriores los tramos se guardaban en un archivo de texto
(`nodos.csv`). En este proyecto cambié ese archivo por una **base de datos
SQLite** (`nodos.db`). Lo que hace el programa es lo mismo, pero ahora los
datos están mejor organizados y la base se encarga de impedir datos
absurdos, como un tiempo de viaje de cero minutos.

## ¿Cómo funciona?

1. Al abrir la página, el programa lee la base de datos una sola vez y arma
   la red en la memoria de la sesión.
2. En **Visor de red** se ven todos los tramos guardados en una tabla.
3. En **Registro** se agrega un tramo nuevo: estación de origen, estación de
   destino, minutos y si solo se puede ir en un sentido. Si escribes una
   estación que no existe, se agrega sola. Los espacios sobrantes se quitan
   y no se aceptan nombres vacíos, minutos en cero ni negativos.
4. Al guardar un tramo, el programa lo escribe en la base y vuelve a leerla
   para que la memoria quede igual que los datos guardados.
5. En **Calculador** se eligen origen y destino en listas desplegables (con
   las estaciones que ya existen, para no equivocarse al escribir) y el
   algoritmo de Dijkstra muestra el recorrido y el tiempo total.

## ¿Cómo está guardada la información?

Dos tablas relacionadas, en lugar de repetir los nombres en cada fila:

- **`nodos`**: catálogo de estaciones (`id_nodo`, `nombre`). Cada nombre
  aparece una sola vez.
- **`conexiones`**: los tramos (`id_origen`, `id_destino`, `peso`,
  `dirigida`). Origen y destino son llaves foráneas que apuntan a `nodos`.

Reglas que la base aplica por sí sola: llaves primarias y foráneas, campos
obligatorios (`NOT NULL`), `CHECK (peso > 0)`, y que no se repita el mismo
tramo ni se conecte una estación consigo misma. Para ver los nombres de las
estaciones en la tabla se usa un `JOIN` entre `conexiones` y `nodos`, y los
datos que escribe el usuario siempre viajan con marcadores `?` (nunca
pegados al texto de la consulta).

## Archivos

```
proyecto_grafos/
├── app.py               # Pantalla en Streamlit (sin sqlite3 ni pandas)
├── db_handler.py        # Todo lo de la base de datos: sqlite3, pandas, JOIN
├── grafos.py            # Clases Nodo, Arista, Grafo y algoritmo de Dijkstra
├── nodos.db             # Base de datos SQLite con datos de prueba
├── requirements.txt     # Librerías con versión exacta
├── requirements-dev.txt # flake8 (solo para revisar el estilo del código)
└── setup.cfg            # Configuración de flake8
```

La idea es separar responsabilidades: `app.py` solo dibuja la pantalla,
`db_handler.py` habla con la base y `grafos.py` hace los cálculos. Si la
base falla (archivo dañado, sin permisos, tramo repetido), `db_handler.py`
avisa con errores propios y `app.py` los muestra con `st.error` o
`st.warning`.

## Herramientas usadas

- Python 3.12 o superior
- Streamlit y pandas (versiones en `requirements.txt`)
- SQLite (módulo `sqlite3`, ya viene con Python)
- DBeaver, para abrir `nodos.db` y comprobar las tablas, las llaves
  foráneas y los registros
- flake8, para revisar que el código cumpla el estilo PEP 8

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
streamlit run app.py
```

Si `nodos.db` no existe, el programa la crea sola con datos de prueba. Si
cambias la base desde DBeaver mientras la página está abierta, recarga la
página del navegador para volver a leerla.

Para revisar el estilo del código:

```bash
pip install -r requirements-dev.txt
python -m flake8
```

## Conclusión del curso

**Lo que aprendí.** En Programación III pasé de escribir un algoritmo suelto
a construir un sistema completo por capas. Aprendí a modelar un grafo con
clases (`Nodo`, `Arista`, `Grafo`) y a implementar Dijkstra, a manejar
errores con varios `except` específicos en lugar de uno genérico, a hacer
una interfaz web con Streamlit, y en este último proyecto a guardar los
datos en una base relacional normalizada y consultarla con `JOIN`. También
aprendí que separar el código en módulos y revisarlo con flake8 lo hace más
fácil de leer, de probar y de cambiar: pasar de CSV a SQLite casi no tocó
el algoritmo ni la pantalla.

**Lo que más me gustó.** La construcción de un sistema completo por capas me gustó mucho, tomando en cuenta que no lo había hecho antes.

**Lo que no me gustó.** El manejo de errores me parece un tema que me falta por explorar y dominar.

**Qué se puede mejorar.** El manejo de las bases de datos con SQL.
