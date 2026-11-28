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
  function button(label, symbol, target, disabled = false) {
    const control = document.createElement('button');
    control.type = 'button';
    control.textContent = symbol;
    control.setAttribute('aria-label', label);
    control.disabled = disabled;
    if (target === number && symbol === String(target)) control.setAttribute('aria-current', 'page');
    control.addEventListener('click', () => {
      showPage(target);
      statusLine.scrollIntoView({block: 'start'});
    });
    return control;
  }
  pagination.append(button('第一页', '<<', 1, number === 1));
  pagination.append(button('上一页', '<', number - 1, number === 1));
  function gap() {
    const marker = document.createElement('span');
    marker.className = 'pagination-gap';
    marker.setAttribute('aria-label', '省略页码');
    marker.textContent = '…';
    pagination.append(marker);
  }
  const first = Math.max(1, number - 3);
  const last = Math.min(total, number + 3);
  if (first > 1) gap();
  for (let target = first; target <= last; target++) {
    pagination.append(button(`第 ${target} 页`, String(target), target));
  }
  if (last < total) gap();
  pagination.append(button('下一页', '>', number + 1, number === total));
  pagination.append(button('最后一页', '>>', total, number === total));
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
