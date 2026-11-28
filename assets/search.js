const field = document.querySelector('input');
const results = document.querySelector('#results');
const statusLine = document.querySelector('#status');
const pagination = document.querySelector('#search-pagination');
const pageSize = Number(results.dataset.pageSize);
const cards = new Map(
  [...document.querySelector('#search-posts').content.querySelectorAll('li')]
    .map(item => [item.querySelector('h2 a').getAttribute('href'), item])
);
let index;
let matches = [];
function showPage(number) {
  const total = Math.ceil(matches.length / pageSize);
  results.replaceChildren(...matches.slice((number - 1) * pageSize, number * pageSize)
    .map(post => cards.get(post.url)));
  pagination.replaceChildren();
  if (total <= 1) return;
  function button(label, target) {
    const control = document.createElement('button');
    control.type = 'button';
    control.textContent = label;
    control.addEventListener('click', () => {
      showPage(target);
      statusLine.scrollIntoView({block: 'start'});
    });
    return control;
  }
  if (number > 1) pagination.append(button('上一页', number - 1));
  const current = document.createElement('span');
  current.setAttribute('aria-current', 'page');
  current.textContent = `第 ${number} / ${total} 页`;
  pagination.append(current);
  if (number < total) pagination.append(button('下一页', number + 1));
}
async function search() {
  const query = field.value.trim().toLowerCase();
  results.replaceChildren();
  pagination.replaceChildren();
  matches = [];
  statusLine.textContent = '';
  if (!query) return;
  try {
    index ??= fetch('../search.json').then(response => {
      if (!response.ok) throw Error();
      return response.json();
    });
    const posts = await index;
    if (query !== field.value.trim().toLowerCase()) return;
    matches = posts.filter(p => p.title.toLowerCase().includes(query) || p.body.toLowerCase().includes(query))
      .sort((a,b) => Number(b.title.toLowerCase().includes(query)) - Number(a.title.toLowerCase().includes(query)));
    showPage(1);
    statusLine.textContent = matches.length ? `找到 ${matches.length} 篇文章` : '没有找到匹配的文章';
  } catch {
    index = undefined;
    statusLine.textContent = '索引加载失败，请重新输入以重试';
  }
}
field.addEventListener('input', search);
