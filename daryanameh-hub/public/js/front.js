/* دریانامه — front.js: the small bar appears once the masthead has gone. Nothing else moves. */
(function () {
  const nav = document.getElementById('nav'), mast = document.querySelector('.mast');
  if (!nav || !mast || !('IntersectionObserver' in window)) { nav && nav.classList.add('is-up'); return; }
  new IntersectionObserver(e => nav.classList.toggle('is-up', !e[0].isIntersecting)).observe(mast);
})();
