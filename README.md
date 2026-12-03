# Doog

Mini buscador académico local en Python. El corpus contiene 500 artículos didácticos en HTML, con 20 textos de 600 a 800 palabras para cada una de las 25 facultades. Conserva las 50 lecturas originales e incorpora 450 textos elaborados para el buscador con casos y ejercicios inspirados en áreas de estudio de la BUAP. El [índice del corpus](corpus/index.html) enlaza a los 20 artículos de cada facultad.

## Uso local

En PowerShell, abre la carpeta del proyecto y ejecuta el programa con Python 3.10 o superior. Usa únicamente la biblioteca estándar y los HTML incluidos.

```powershell
python app.py
```

Abre la URL que muestra Doog en la terminal. Escribe una consulta como **minería de datos**. El selector **Facultad** limita las coincidencias. La casilla **Todos los términos** exige que aparezcan todas las palabras relevantes de la consulta. La búsqueda inicial acepta documentos con cualquiera de ellas. El botón **Comparar rankings** muestra las primeras diez posiciones de BM25, PageRank y el método mixto.

En **Grafo**, la vista visual agrupa los 500 nodos por facultad. El tamaño de cada nodo representa el PageRank. Abre una facultad para ver las flechas entre sus artículos y elige un nodo para consultar sus enlaces, PageRank y HITS. La **Lista de artículos** mantiene el acordeón ordenado por PageRank. **Ver grafo en JSON** exporta los nodos y enlaces de todo el corpus.

Usa `python app.py --solo-local` para abrir Doog solo en tu equipo, en `http://127.0.0.1:8000`. Para cambiar de puerto, agrega `--puerto 8080`. Para detener el servidor, presiona `Ctrl+C`.

### Compartir Doog en la red local

Conecta ambos equipos a la misma red. En Windows, `python app.py` detecta una conexión Wi-Fi o Ethernet activa con puerta de enlace y muestra la URL que puedes compartir con el docente. El servidor acepta conexiones de esa subred mientras está en ejecución.

Si la detección no encuentra una interfaz compatible, Doog abre en `127.0.0.1`. Para elegir una interfaz manualmente en Windows, ejecuta `ipconfig` y toma la **Dirección IPv4** y la **Máscara de subred** del adaptador conectado. Usa esos valores separados por `/` al arrancar Doog.

```powershell
python app.py --red-local 192.168.1.20/255.255.255.0
```

El ejemplo muestra `http://192.168.1.20:8000`. También puedes usar un prefijo como `/24`. La opción manual funciona con una IPv4 y máscara conocidas en otros sistemas operativos.

Si Windows solicita permiso de firewall para Python en una red privada de confianza, permítelo para esa red.

### Consulta y validación desde la terminal

```powershell
python app.py --consulta "minería de datos" --orden bm25
python app.py --consulta "minería de datos" --orden pagerank
python app.py --verificar
```

La validación comprueba el reparto de los 500 artículos, el conteo de palabras de sus párrafos y la accesibilidad de los HTML desde el índice, además de los enlaces internos.

## Recorrido de una consulta

1. **Crawling.** El recorrido en anchura parte de `corpus/index.html` y sigue enlaces HTML locales. Los artículos tienen un metadato `faculty`, un título y párrafos dentro de `<article>`.
2. **Grafo.** Cada artículo es un nodo. Las referencias entre artículos son aristas dirigidas. La página semilla facilita el descubrimiento.
3. **Índice invertido.** Cada término apunta a los artículos en los que aparece y a su frecuencia. El título y los párrafos se tokenizan con las mismas reglas que la consulta. Se normalizan mayúsculas y tildes vocálicas, se conserva la ñ y se omiten palabras muy frecuentes como «de» o «la».
4. **Recuperación.** La consulta combina las listas del índice mediante unión o intersección, según la casilla **Todos los términos**, y aplica el filtro por facultad.
5. **Ranking.** BM25 pondera frecuencia, rareza y longitud. PageRank se calcula globalmente con amortiguación de 0.85 y distribuye la masa de nodos sin salidas. HITS calcula, sobre el corpus completo, dos puntuaciones normalizadas para cada página, una de hub y otra de autoridad.
6. **Resultados.** Los candidatos recuperados se pueden ordenar por cualquiera de las señales disponibles. El método mixto pondera BM25 al 75 % y PageRank al 25 %. Cada señal se divide primero entre su máximo en ese conjunto de candidatos. La interfaz presenta un fragmento con las palabras halladas y un enlace al HTML.

## Referencias

- [Directorio de unidades académicas de la BUAP](https://www.buap.mx/content/unidades-acad%C3%A9micas)
- [Oferta educativa de la BUAP](https://www.buap.mx/oferta-educativa)
- [Programa de Minería de Datos de la Facultad de Ciencias de la Computación](https://secreacademica.cs.buap.mx/Planes/ContenidosMum/LCCSEM18/ICCS%20257_MineriadeDatos_30012019.pdf)
- [Robertson y Zaragoza, BM25](https://doi.org/10.1561/1500000019)
- [Page, Brin, Motwani y Winograd, PageRank](https://storm.cis.fordham.edu/~gweiss/selected-papers/classic-pagerank-paper.pdf)
- [Kleinberg, HITS](https://www.cs.cornell.edu/courses/cs6241/2019sp/readings/Kleinberg-1998-HITS.pdf)
