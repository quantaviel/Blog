const macros = {};
for (const formula of document.querySelectorAll('article .math')) {
  katex.render(formula.textContent, formula, {
    displayMode: formula.classList.contains('display'),
    output: 'htmlAndMathml',
    throwOnError: false,
    strict: 'ignore',
    trust: false,
    macros,
  });
}
