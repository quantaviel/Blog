const narrow = window.matchMedia('(max-width: 700px)');
const contents = document.querySelector('aside details');
function fitContents() {
  contents.open = !narrow.matches;
}
fitContents();
narrow.addEventListener('change', fitContents);

for (const table of document.querySelectorAll('article table')) {
  const wrapper = document.createElement('div');
  wrapper.className = 'table-scroll';
  table.before(wrapper);
  wrapper.append(table);
}

for (const formula of document.querySelectorAll('article math[display="block"]')) {
  const wrapper = document.createElement('span');
  wrapper.className = 'math-scroll';
  formula.before(wrapper);
  wrapper.append(formula);
}
