io.stderr:write("guillemets.lua loaded\n")

-- Replace << and >> with « and » (skips Code/Math)
function Inlines(inlines)
  for i, inl in ipairs(inlines) do
    if inl.t == "Str" then
      inl.text = inl.text:gsub("<<", "«"):gsub(">>", "»")
    end
    -- Code / Math остаются как есть
  end
  return inlines
end
