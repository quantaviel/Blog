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

for (const code of document.querySelectorAll('article pre > code')) {
  const pre = code.parentElement;
  const wrapper = document.createElement('div');
  wrapper.className = 'code-block';
  const toolbar = document.createElement('div');
  toolbar.className = 'code-toolbar';
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = '复制';
  button.setAttribute('aria-label', '复制代码');
  button.setAttribute('aria-live', 'polite');
  toolbar.append(button);
  pre.before(wrapper);
  wrapper.append(toolbar, pre);
  let reset;
  button.addEventListener('click', async () => {
    clearTimeout(reset);
    button.disabled = true;
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = '已复制';
    } catch {
      button.textContent = '复制失败，请重试';
    } finally {
      button.disabled = false;
      reset = setTimeout(() => { button.textContent = '复制'; }, 2000);
    }
  });
}
