-- filters/macros.lua
-- Replaces:
-- \ass{X}    -> ARTSS1-X
-- \sample{X} -> Выборка №X
-- \arcmin    -> ′
-- \arcsec    -> ″
-- \degr      -> °

local function replace_all(s)
  -- команды с аргументом
  s = s:gsub("\\ass%s*%{([^}]*)%}", "ARTSS1-%1")
  s = s:gsub("\\sample%s*%{([^}]*)%}", "Выборка №%1")

  -- одиночные команды (поддержка \cmd и \cmd{})
  s = s:gsub("\\arcmin%s*%{%s*%}", "′")
  s = s:gsub("\\arcmin", "′")

  s = s:gsub("\\arcsec%s*%{%s*%}", "″")
  s = s:gsub("\\arcsec", "″")

  s = s:gsub("\\degr%s*%{%s*%}", "°")
  s = s:gsub("\\degr", "°")

  return s
end

local function walk_inlines(inlines)
  for i = 1, #inlines do
    local inl = inlines[i]

    if inl.t == "Str" then
      inl.text = replace_all(inl.text)

    elseif inl.t == "Math" then
      -- применяем замены внутри $...$ и $$...$$
      inl.text = replace_all(inl.text)

    elseif inl.t == "Quoted" or inl.t == "Span" or inl.t == "Link" then
      inl.content = walk_inlines(inl.content)

    elseif inl.t == "Emph" or inl.t == "Strong"
        or inl.t == "Strikeout" or inl.t == "Underline"
        or inl.t == "SmallCaps" or inl.t == "Superscript"
        or inl.t == "Subscript" then
      inl.content = walk_inlines(inl.content)

    elseif inl.t == "Code" then
      -- не трогаем код
    end
  end
  return inlines
end

function Para(el)
  el.content = walk_inlines(el.content)
  return el
end

function Plain(el)
  el.content = walk_inlines(el.content)
  return el
end

function Header(el)
  el.content = walk_inlines(el.content)
  return el
end

-- на всякий: подписи к рисункам/таблицам и т.п.
function Caption(el)
  if el.long then el.long = walk_inlines(el.long) end
  if el.short then el.short = walk_inlines(el.short) end
  return el
end
