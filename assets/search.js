const field = document.querySelector('input');
const results = document.querySelector('#results');
const statusLine = document.querySelector('#status');
const cards = new Map(
  [...document.querySelector('#search-posts').content.querySelectorAll('li')]
    .map(item => [item.querySelector('h2 a').getAttribute('href'), item])
);
let index;
async function search() {
  const query = field.value.trim().toLowerCase();
  results.replaceChildren();
  statusLine.textContent = '';
  if (!query) return;
  try {
    index ??= fetch('../search.json').then(response => {
      if (!response.ok) throw Error();
      return response.json();
    });
    const posts = await index;
    if (query !== field.value.trim().toLowerCase()) return;
    const matches = posts.filter(p => p.title.toLowerCase().includes(query) || p.body.toLowerCase().includes(query))
      .sort((a,b) => Number(b.title.toLowerCase().includes(query)) - Number(a.title.toLowerCase().includes(query)));
    results.replaceChildren();
    for (const post of matches) {
      results.append(cards.get(post.url));
    }
    statusLine.textContent = matches.length ? `找到 ${matches.length} 篇文章` : '没有找到匹配的文章';
  } catch {
    index = undefined;
    statusLine.textContent = '索引加载失败，请重新输入以重试';
  }
}
field.addEventListener('input', search);
