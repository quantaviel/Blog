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
