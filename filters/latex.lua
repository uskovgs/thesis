-- Pandoc expands Markdown macros in math, but leaves their textual expansions
-- as raw TeX. Parse these with its LaTeX reader before writing HTML.
local file = assert(io.open("common/preamble.qmd"))
local macros = file:read("*a")
file:close()

local function latex(text)
  return pandoc.read(text, "latex").blocks
end

function RawInline(el)
  if el.format ~= "tex" and el.format ~= "latex" then return end
  local blocks = latex(el.text)
  if #blocks == 1 and blocks[1].content then
    local result = blocks[1].content
    if el.text:match("%s$") then result:insert(pandoc.Space()) end
    return result
  end
  quarto.log.warning("Не удалось разобрать команду " .. el.text)
  return pandoc.Str(el.text)
end

function RawBlock(el)
  if el.format ~= "tex" and el.format ~= "latex" then return end
  if el.text:match("^\\begin{tabular}") then
    local blocks = latex(macros .. "\n" .. el.text)
    assert(#blocks == 1 and blocks[1].t == "Table", "Ошибка разбора tabular")
    return pandoc.Div(blocks, {class = "table-scroll"})
  end
  return latex(el.text)
end
