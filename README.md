# Doog

Mini buscador académico local en Python. Incluye 50 artículos originales, con diez textos de 600 a 800 palabras por facultad. Los temas se inspiran en áreas de estudio de la BUAP. La colección inicia en [corpus/index.html](corpus/index.html).

| Facultad | Artículos | Ejemplos de temas |
| --- | ---: | --- |
| Ciencias de la Computación | 10 | Minería de datos, agrupamiento, búsqueda, grafos |
| Arquitectura | 10 | Diseño bioclimático, agua urbana, patrimonio |
| Ingeniería | 10 | Estructuras, hidráulica, logística, energía |
| Economía | 10 | Inflación, empleo, econometría, comercio |
| Filosofía y Letras | 10 | Argumentación, literatura, historia urbana, antropología |

## Uso local

En PowerShell, abre la carpeta del proyecto y ejecuta el programa con Python 3.10 o superior. Usa únicamente la biblioteca estándar y los HTML incluidos.

```powershell
python app.py
```

Abre [Doog](http://127.0.0.1:8000). Escribe una consulta como **minería de datos**. El selector **Facultad** limita las coincidencias. La casilla **Todos los términos** exige que aparezcan todas las palabras relevantes de la consulta. La búsqueda inicial acepta documentos con cualquiera de ellas. El botón **Comparar rankings** muestra las primeras diez posiciones de BM25, PageRank y el método mixto. La sección **Grafo** muestra enlaces, PageRank, hubs y autoridades en un acordeón por artículo, con una exportación en JSON.

El servidor escucha en `127.0.0.1`. Para usar otro puerto, ejecuta `python app.py --puerto 8080`. Para detenerlo, presiona `Ctrl+C`.

### Consulta y validación desde la terminal

```powershell
python app.py --consulta "minería de datos" --orden bm25
python app.py --consulta "minería de datos" --orden pagerank
python app.py --verificar
```

La validación comprueba los 50 artículos, la distribución por facultad, el conteo de palabras de los párrafos y los enlaces internos. La colección entregada tiene entre 627 y 667 palabras por artículo, 228 enlaces dirigidos entre lecturas y 4,777 términos en el índice.

## Recorrido de una consulta

1. **Crawling.** El recorrido en anchura parte de `corpus/index.html` y sigue enlaces HTML locales. Los artículos tienen un metadato `faculty`, un título y párrafos dentro de `<article>`.
2. **Grafo.** Cada artículo es un nodo. Las referencias entre artículos son aristas dirigidas. La página semilla facilita el descubrimiento.
3. **Índice invertido.** Cada término apunta a los artículos en los que aparece y a su frecuencia. El título y los párrafos se tokenizan con las mismas reglas que la consulta. Se normalizan mayúsculas y tildes vocálicas, se conserva la ñ y se omiten palabras muy frecuentes como «de» o «la».
4. **Recuperación.** La consulta combina las listas del índice mediante unión o intersección, según la casilla **Todos los términos**, y aplica el filtro por facultad.
5. **Ranking.** BM25 pondera frecuencia, rareza y longitud. PageRank se calcula globalmente con amortiguación de 0.85 y distribuye la masa de nodos sin salidas. HITS calcula, sobre el corpus completo, dos puntuaciones normalizadas para cada página, una de hub y otra de autoridad.
6. **Resultados.** Los candidatos recuperados se pueden ordenar por cualquiera de las señales disponibles. El método mixto pondera BM25 al 75 % y PageRank al 25 %. Cada señal se divide primero entre su máximo en ese conjunto de candidatos. La interfaz presenta un fragmento con las palabras halladas y un enlace al HTML.

## Comparación observada

La búsqueda **minería de datos**, con todas las facultades y coincidencia de cualquiera de los términos, devuelve 33 artículos.

| Posición | BM25 | PageRank | Mixto |
| ---: | --- | --- | --- |
| 1 | Minería de datos y descubrimiento de patrones | Minería de datos y descubrimiento de patrones | Minería de datos y descubrimiento de patrones |
| 2 | Recuperación de información e índices invertidos | Economía pública, impuestos y presupuesto | Recuperación de información e índices invertidos |
| 3 | Grafos dirigidos, PageRank y HITS | Econometría y evaluación con diferencias en diferencias | Grafos dirigidos, PageRank y HITS |

En esta consulta, los tres métodos coinciden en el primer artículo. Economía pública recibe suficientes referencias en el grafo para llegar al segundo lugar por PageRank. El método mixto mantiene en segundo lugar el artículo de recuperación de información, que obtiene una puntuación textual mayor.

## Referencias

- [Oferta educativa de la BUAP](https://www.buap.mx/oferta-educativa)
- [Programa de Minería de Datos de la Facultad de Ciencias de la Computación](https://secreacademica.cs.buap.mx/Planes/ContenidosMum/LCCSEM18/ICCS%20257_MineriadeDatos_30012019.pdf)
- [Robertson y Zaragoza, BM25](https://doi.org/10.1561/1500000019)
- [Page, Brin, Motwani y Winograd, PageRank](https://storm.cis.fordham.edu/~gweiss/selected-papers/classic-pagerank-paper.pdf)
- [Kleinberg, HITS](https://www.cs.cornell.edu/courses/cs6241/2019sp/readings/Kleinberg-1998-HITS.pdf)
