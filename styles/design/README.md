# Instrument: el sistema visual del libro

El libro usa el mismo sistema que el sitio personal desde diciembre de 2026:
"Instrument", académico y sobrio. La fuente de verdad de los colores es
`assets/css/tokens.css` del repositorio del sitio; `tokens.json` los replica,
añade lo que el libro necesita (bloques, figuras, escalas tipográficas de la
web y del papel) y es el valor canónico cuando los dos difieran.

## La idea

Módulos blancos sobre un lienzo gris, separados por filetes de 1 px (0.4 pt en
papel), como los paneles de un instrumento de medida. Tres voces de color, cada
una con un trabajo:

- **Tinta** lleva la estructura: títulos, filetes de resultado, texto.
- **Cereza** marca énfasis y acción: Supuesto, Cuidado, enlaces, la serie que
  importa en una figura.
- **Azul de apoyo** anota: prefijo de capítulo, números de figura y tabla,
  etiquetas de Ejemplo e Intuición, la ventana de pronóstico.

Lo demás es gris apagado. Esquinas rectas, sin sombras, sin degradados.

## Tipografía

- IBM Plex Serif para el texto; STIX Two Math para la matemática del PDF (no
  existe una Plex Math; STIX Two es la que mejor casa en peso y altura de x
  con Plex Serif entre las seis probadas con ecuaciones reales del libro).
- IBM Plex Sans para títulos, la pregunta económica, leyendas y figuras.
- IBM Plex Mono para código y para todos los rótulos: versalitas con tracking
  de 0.06 em, al peso 500, como `.label` en el sitio.

Los archivos están en `styles/fonts/` (TTF para LuaLaTeX y matplotlib, woff2
para la web), todos bajo SIL OFL 1.1.

## Dónde vive cada cosa

| Pieza | Archivo |
|:------|:--------|
| Tokens canónicos | `styles/design/tokens.json` |
| Reglas HTML (Bootstrap 5 + SCSS) | `styles/book.scss` |
| Tipografías web | `styles/fonts.css` |
| Preámbulo LaTeX: títulos, bloques, leyendas, portada | `styles/book.tex` |
| Estilo de las figuras | `styles/matplotlib.mplstyle` y `PALETTE` en `code/python/macrobook/style.py` |
| Tema de resaltado de código | `styles/instrument.theme` |
| Bloques sin numeración, soluciones, rótulos de leyenda en HTML | `filters/blocks.lua` |
| Tarjeta social | `styles/design/tarjeta-social.html` → `styles/social-card.png` (`scripts/tarjeta_social.py`) |
| Motivo de la portada (abanico) | TikZ en `styles/book.tex`; SVG en `index.qmd`; copia en `portada-motivo.svg` |

Para cambiar un color o un tamaño: primero `tokens.json`, después
`book.scss`, `book.tex` y `matplotlib.mplstyle` (y `style.py` si es de
figura). Las desviaciones deliberadas entre web y PDF están en
`NOTAS-IMPLEMENTACION.md`.

## Los ocho bloques

La identidad de cada bloque la dan el rótulo y el filete, nunca sólo el color,
de modo que los ocho sobreviven a una impresión en escala de grises.

| Bloque | Rótulo | Tratamiento |
|:-------|:-------|:------------|
| Supuesto (numerado) | cereza | lavado cereza, barra cereza de 3 px a la izquierda, filete |
| Definición (numerada) | tinta | módulo gris tenue con filete |
| Resultado (numerado) | tinta | sin fondo; filete de tinta de 2 px arriba y de 1 px abajo; enunciado en cursiva |
| Algoritmo (pasos numerados) | azul | marco de filete fuerte; pasos en mono gris |
| Ejemplo (numerado) | azul | placa blanca con filete fuerte y un cuadrado azul antes del rótulo |
| Intuición | azul | filete punteado azul de 2 px a la izquierda |
| Cuidado | cereza | filete cereza arriba y barra cereza de 3 px a la izquierda |
| Ejercicio (numerado) | gris | filete arriba; la solución se pliega en la web y se imprime una talla menos en el PDF |

## Accesibilidad

Todo color de texto cumple AA sobre todas las superficies del libro (gris
apagado 6.1:1 en el peor caso, cereza-tinta 7.5:1, azul-tinta 6.6:1). Las
paletas de series y de rellenos apilados pasan el validador de daltonismo
(pares adyacentes, protanopía y deuteranopía) con el estilo de línea y el
marcador, o los separadores blancos y la leyenda, como segunda señal. El ámbar
`#BE8C1F` sólo se usa sobre blanco (3.02:1), que es donde se dibujan las
figuras.
