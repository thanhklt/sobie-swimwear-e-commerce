const AUTOPLAY_DELAY = 5000;

for (const carousel of document.querySelectorAll('[data-home-carousel]')) {
  const slides = [...carousel.querySelectorAll('[data-carousel-slide]')];
  const dots = [...carousel.querySelectorAll('[data-carousel-dot]')];
  const previous = carousel.querySelector('[data-carousel-prev]');
  const next = carousel.querySelector('[data-carousel-next]');
  const status = carousel.querySelector('[data-carousel-status]');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let current = 0;
  let timer;
  let mouseInside = false;
  let focusInside = carousel.contains(document.activeElement)
    && document.activeElement.matches(':focus-visible');

  function scheduleAutoplay() {
    clearTimeout(timer);
    if (mouseInside || focusInside || document.hidden || reducedMotion.matches) return;
    timer = setTimeout(() => show(current + 1, false, false), AUTOPLAY_DELAY);
  }

  function show(index, moveFocus = false, announce = true) {
    current = (index + slides.length) % slides.length;
    if (moveFocus) dots[current].focus();
    slides.forEach((slide, position) => {
      slide.hidden = position !== current;
      if (position === current) dots[position].setAttribute('aria-current', 'true');
      else dots[position].removeAttribute('aria-current');
    });
    if (announce) status.textContent = slides[current].querySelector('h2').textContent;
    scheduleAutoplay();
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
  carousel.addEventListener('pointerenter', event => {
    if (event.pointerType !== 'mouse') return;
    mouseInside = true;
    scheduleAutoplay();
  });
  carousel.addEventListener('pointerleave', event => {
    if (event.pointerType !== 'mouse') return;
    mouseInside = false;
    scheduleAutoplay();
  });
  carousel.addEventListener('focusin', event => {
    if (!event.target.matches(':focus-visible')) return;
    focusInside = true;
    scheduleAutoplay();
  });
  carousel.addEventListener('focusout', event => {
    if (carousel.contains(event.relatedTarget)) return;
    focusInside = false;
    scheduleAutoplay();
  });
  document.addEventListener('visibilitychange', scheduleAutoplay);
  reducedMotion.addEventListener('change', scheduleAutoplay);
  carousel.querySelector('[data-carousel-controls]').hidden = false;
  scheduleAutoplay();
}
