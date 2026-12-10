--[[
  blocks.lua - bloques de contenido del libro.

  Se ejecuta DESPUÉS de los filtros de Quarto (véase `filters:` en _quarto.yml),
  de modo que las cabeceras de los entornos numerados (Supuesto, Definición,
  Ejemplo, Ejercicio) ya existen cuando las reformatea.

  Hace tres cosas:
   1. Convierte los divs sin numeración (.intuicion, .cuidado, .solucion,
      .pregunta, .datos-usados) en entornos LaTeX propios; en HTML los deja
      intactos porque styles/book.scss se encarga de ellos.
   2. Envuelve las soluciones en <details> en HTML y las omite por completo
      cuando `mostrar-soluciones: false`.
   3. Sustituye los paréntesis del nombre en las cabeceras de los entornos
      numerados por un punto medio: "Supuesto 5.1 (nombre)" -> "Supuesto 5.1 · nombre".
   4. Numera el capítulo 0 en el PDF (véase `Header` más abajo).
   5. En HTML, aísla el rótulo de las leyendas en un <span class="float-label">.

  Convención: dentro de un .panel-tabset los títulos de pestaña se escriben
  como encabezados de nivel 4 (####). Con number-depth: 2 y toc-depth: 2 salen
  en el PDF como etiqueta sin numerar y no entran en el índice.
--]]

local show_solutions = true

local latex_env = {
  intuicion = "intuicionblock",
  cuidado = "cuidadoblock",
  solucion = "solucionblock",
  pregunta = "preguntablock",
  ["datos-usados"] = "datosblock",
}

local html_label = {
  intuicion = "Intuición",
  cuidado = "Cuidado",
  pregunta = "La pregunta económica",
  ["datos-usados"] = "Datos utilizados",
}

-- 5. En HTML, separa el rótulo de las leyendas ("Figura 4.1", "Tabla 4.1",
--    "Algoritmo 4.1") en un <span class="float-label"> para que book.scss lo
--    componga en mono azul, como los números de figura del sitio, y quita los
--    dos puntos. Cuando este filtro corre, Quarto ya escribió <figcaption>
--    como HTML crudo y la leyenda es el bloque Plain que lo sigue, cuyos
--    primeros inlines son Str("Figura"), Str(nbsp), Str("4.1"), Str(":").
local function label_float_captions(blocks)
  if not quarto.doc.is_format("html") then return nil end
  for i, b in ipairs(blocks) do
    local nb = blocks[i + 1]
    if b.t == "RawBlock" and b.text:find("<figcaption") and nb
       and (nb.t == "Plain" or nb.t == "Para") and #nb.content >= 4
       and nb.content[1].t == "Str" and nb.content[3].t == "Str"
       and nb.content[4].t == "Str" and nb.content[4].text == ":"
       and nb.content[3].text:match("^[%d%.]+$") then
      local label = pandoc.Span(
        { nb.content[1], nb.content[2], nb.content[3] }, { class = "float-label" })
      local rest = pandoc.List({ label })
      for j = 5, #nb.content do rest:insert(nb.content[j]) end
      nb.content = rest
    end
  end
  return blocks
end

local function has_class(el, name)
  for _, c in ipairs(el.classes) do
    if c == name then return true end
  end
  return false
end

function Meta(meta)
  local v = meta["mostrar-soluciones"]
  if v ~= nil then
    if type(v) == "boolean" then
      show_solutions = v
    else
      show_solutions = (pandoc.utils.stringify(v) ~= "false")
    end
  end
  return meta
end

function Div(el)
  for class, env in pairs(latex_env) do
    if has_class(el, class) then
      if class == "solucion" and not show_solutions then
        return {}
      end
      if quarto.doc.is_format("latex") then
        local out = pandoc.List({ pandoc.RawBlock("latex", "\\begin{" .. env .. "}") })
        out:extend(el.content)
        out:insert(pandoc.RawBlock("latex", "\\end{" .. env .. "}"))
        return out
      elseif quarto.doc.is_format("html") and class == "solucion" then
        local out = pandoc.List({ pandoc.RawBlock("html",
          '<details class="solucion"><summary>Ver solución</summary><div class="solucion-cuerpo">') })
        out:extend(el.content)
        out:insert(pandoc.RawBlock("html", "</div></details>"))
        return out
      end
      return el
    end
  end
  return el
end

-- "Supuesto 5.1 (Identificación recursiva)" -> "Supuesto 5.1 · Identificación recursiva"
function Span(el)
  if not quarto.doc.is_format("html") then return el end
  if not has_class(el, "theorem-title") then return el end
  local inlines = el.content
  if #inlines == 1 and inlines[1].t == "Strong" then
    local inner = inlines[1].content
    local text = pandoc.utils.stringify(inner)
    local head, note = text:match("^(.-)%s*%((.+)%)%s*$")
    if head and note then
      inlines[1].content = pandoc.Inlines({
        pandoc.Str(head), pandoc.Space(), pandoc.Str("·"), pandoc.Space(), pandoc.Str(note) })
      el.content = inlines
    end
  end
  return el
end

--[[ Capítulo 0.
  Quarto numera los capítulos de un libro desde 1 y trata el 0 como "sin
  número", así que el capítulo de preliminares se declara .unnumbered y lleva
  el número escrito a mano: [0]{.chapter-number} en el título y
  [0.x]{.header-section-number} en cada sección de nivel 2. En HTML eso
  reproduce exactamente el marcado de un capítulo numerado. En LaTeX, este
  filtro lo convierte en un \chapter numerado con el contador en -1 (sale
  "Capítulo 0") y en \section numeradas (0.1, 0.2, ...), de modo que el PDF
  usa la misma tipografía y el mismo índice que el resto del libro.
--]]
local function span_with_class(inlines, class)
  for _, il in ipairs(inlines) do
    if il.t == "Span" and has_class(il, class) then return il end
  end
  return nil
end

local function without_number(inlines)
  local out = pandoc.Inlines({})
  local skipping = false
  for _, il in ipairs(inlines) do
    if il.t == "Span" and (has_class(il, "header-section-number")
                            or has_class(il, "chapter-number")) then
      skipping = true
    elseif skipping and (il.t == "Space"
                          or (il.t == "Str" and il.text == "\u{a0}")) then
      -- separator between the number and the title: drop it
    else
      skipping = false
      out:insert(il)
    end
  end
  return out
end

function Header(el)
  if not quarto.doc.is_format("latex") then return nil end
  if el.level == 1 and has_class(el, "capitulo-cero") then
    local title = span_with_class(el.content, "chapter-title")
    local inlines = title and title.content or without_number(el.content)
    local tex = pandoc.write(pandoc.Pandoc({ pandoc.Plain(inlines) }), "latex")
    return pandoc.RawBlock("latex",
      "\\setcounter{chapter}{-1}\n\\chapter{" .. tex .. "}\\label{"
      .. el.identifier .. "}")
  end
  if el.level == 2 and span_with_class(el.content, "header-section-number") then
    el.content = without_number(el.content)
    el.classes = el.classes:filter(function(c) return c ~= "unnumbered" end)
    return el
  end
  return nil
end

return { { Meta = Meta }, { Div = Div, Span = Span, Header = Header }, { Blocks = label_float_captions } }
