const narrow = window.matchMedia('(max-width: 700px)');
const contents = document.querySelector('aside details');
function fitContents() {
  contents.open = !narrow.matches;
}
fitContents();
narrow.addEventListener('change', fitContents);
