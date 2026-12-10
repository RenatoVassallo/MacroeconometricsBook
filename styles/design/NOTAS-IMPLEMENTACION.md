# Notas de implementación del sistema Instrument

Qué se implementó, qué difiere entre la web y el PDF, y por qué. El sistema
anterior (Warm Folio, septiembre de 2026) queda en el historial de Git.

## Desviaciones deliberadas

1. **Panel de código claro en los dos formatos.** El sitio usa un panel negro
   con texto claro. En el libro el panel es `#F7F7F7` con filete en la web y
   en el PDF: los dos formatos coinciden y el papel no se llena de tinta. El
   tema `instrument.theme` traslada la idea "monocromo más cereza" de
   `chroma.css`: palabras clave en cereza, nombres de función en tinta
   seminegrita, cadenas en azul de apoyo, comentarios en gris cursiva.
2. **Matemática en la web.** Quarto usa MathJax y se dejó así; en la web la
   matemática sale con las tipografías de MathJax y no con STIX Two Math, que
   sólo usa el PDF.
3. **Figuras en Plex Sans, no en mono.** El sitio rotula sus gráficos SVG en
   mono. Las figuras del libro son densas (cuadrículas de respuestas al
   impulso con muchos paneles) y la mono es ancha; se usa Plex Sans para
   etiquetas, ejes y leyendas.
4. **Paleta de series ampliada.** El sitio sólo tiene cereza y azul como
   cromáticos. Seis series necesitan más: se añaden ámbar `#BE8C1F`, verde
   `#2E8B62` y, en los apilados, violeta `#7A5BA8`, elegidos y ordenados con el
   validador de daltonismo. Tinta y gris de contexto son voces de estructura,
   no de identidad.
5. **Tema oscuro.** El sitio tiene paleta oscura; el libro no la publica.
6. **Algoritmo en PDF.** Es un flotante con estilo `ruled` (filete arriba y
   abajo) en lugar del marco con rótulo azul de la web: tcolorbox no puede
   envolver un flotante sin romper su colocación.
7. **Rótulo de las leyendas en la web.** Quarto 1.11 escribe "Figura 4.1:" como
   texto plano dentro de `<figcaption>`; `filters/blocks.lua` lo aísla en un
   `<span class="float-label">` para componerlo en mono azul. En el PDF lo
   hace `\DeclareCaptionLabelFormat`.

## Cosas que rompieron y cómo se resolvieron

- **Tracking y TikZ.** `\addfontfeature{LetterSpace=...}` dentro de un nodo de
  TikZ o de la cabecera de un teorema rompe el análisis de coordenadas de
  TikZ. Las familias con tracking se declaran una vez con `\newfontfamily`
  (`\inlabelface`, `\intitleface`, `\inheadingface`) y se usan como fuentes.
- **Tracking y babel.** Quarto carga babel con `bidi=basic` en LuaTeX. El
  espaciado entre letras de luaotfload mete kerns en los nodos discrecionales
  de un guion explícito ("impulso-respuesta" en el nombre de una definición) y
  el filtro bidi se cae con "attempt to compare nil with number". El libro
  pasa `babeloptions: [bidi=default]`; no necesita bidireccionalidad.
- **"CHAPTER 4".** `\chapapp` daba "Chapter" con la configuración que genera
  Quarto, también en el sistema anterior. `\chapterformat` escribe "Capítulo"
  a mano.
- **Ganchos y `#`.** Dentro de `\AtBeginDocument` el código se guarda tal cual:
  `\DeclareCaptionLabelFormat` lleva `#1` simple, mientras que
  `\newtheoremstyle` sigue necesitando `##1` porque su argumento pasa por un
  `\xdef`.
- **Plex en matplotlib.** Los OTF de Plex (contornos CFF) se incrustan en el
  PDF con una advertencia de poppler y un torrente de mensajes de fontTools;
  por eso `styles/fonts/` lleva los TTF, que LuaLaTeX y matplotlib usan por
  igual, y `use_style()` registra `.ttf` y `.otf`.

## Tamaños

- Plex Serif tiene una altura de x mayor que EB Garamond: el cuerpo pasa de
  10.5 a 10 pt con interlineado 1.07, y el libro gana unas 18 páginas (236
  frente a 218).
- Código: `Scale=0.82` de la mono en el PDF y 0.8 rem en la web; 64 caracteres
  siguen cabiendo en la columna de 4.5 in.

## Pendiente

- Imagen de portada para el sitio (la ficha del libro en Teaching) con el mismo
  abanico, si se quiere que coincidan.
