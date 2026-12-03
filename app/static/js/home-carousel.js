for (const carousel of document.querySelectorAll('[data-home-carousel]')) {
  const slides = [...carousel.querySelectorAll('[data-carousel-slide]')];
  const dots = [...carousel.querySelectorAll('[data-carousel-dot]')];
  const previous = carousel.querySelector('[data-carousel-prev]');
  const next = carousel.querySelector('[data-carousel-next]');
  const status = carousel.querySelector('[data-carousel-status]');
  let current = 0;

  function show(index, moveFocus = false) {
    current = (index + slides.length) % slides.length;
    if (moveFocus) dots[current].focus();
    slides.forEach((slide, position) => {
      slide.hidden = position !== current;
      if (position === current) dots[position].setAttribute('aria-current', 'true');
      else dots[position].removeAttribute('aria-current');
    });
    status.textContent = slides[current].querySelector('h2').textContent;
  }

  previous.addEventListener('click', () => show(current - 1));
  next.addEventListener('click', () => show(current + 1));
  dots.forEach((dot, index) => dot.addEventListener('click', () => show(index)));
  carousel.addEventListener('keydown', event => {
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      show(current + (event.key === 'ArrowLeft' ? -1 : 1), true);
    }
  });
  carousel.querySelector('[data-carousel-controls]').hidden = false;
}
