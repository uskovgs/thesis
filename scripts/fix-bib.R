# Replace whole journal commands so that e.g. \apj never matches \apjl.
lines <- readLines("common/journal_names.tex", warn = FALSE)
pattern <- "^\\\\newcommand\\\\([A-Za-z]+)\\{(.*)\\}.*$"
lines <- grep(pattern, lines, value = TRUE)
journals <- setNames(sub(pattern, "\\2", lines), sub(pattern, "\\1", lines))

bib <- readLines("references.bib", warn = FALSE)
match <- gregexpr("\\\\[a-zA-Z]+", bib)
regmatches(bib, match) <- lapply(regmatches(bib, match), function(tokens) {
  replacements <- journals[substring(tokens, 2)]
  ifelse(is.na(replacements), tokens, replacements)
})
bib <- gsub("<e1>z<\\raisebox{-0.5ex}\\textasciitilde</e1>", "z ≲ ", bib, fixed = TRUE)
writeLines(bib, "references-fixed.bib")
