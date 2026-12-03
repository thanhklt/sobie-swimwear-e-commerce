(() => {
  const sort = document.getElementById('listing-sort');
  if (sort) sort.addEventListener('change', () => sort.form.requestSubmit());

  const form = document.getElementById('catalog-filter-form');
  if (form) {
    form.addEventListener('change', event => {
      if (event.target.matches('input[type="checkbox"][name="category"], input[type="checkbox"][name="collection"]')) {
        form.requestSubmit();
      }
    });
  }

  // Range controls only synchronize UI; the server validates and filters prices.
  const lowerInput = document.getElementById('filter-min-price');
  const upperInput = document.getElementById('filter-max-price');
  const lowerSlider = document.getElementById('price-range-min');
  const upperSlider = document.getElementById('price-range-max');
  const track = document.getElementById('price-range-slider');
  if (!lowerInput || !upperInput || !lowerSlider || !upperSlider || !track) return;

  const minimum = Number(lowerSlider.min);
  const maximum = Number(lowerSlider.max);
  const clamp = value => Math.max(minimum, Math.min(maximum, value));

  function synchronize() {
    const lower = lowerInput.value === '' ? minimum : lowerInput.valueAsNumber;
    const upper = upperInput.value === '' ? maximum : upperInput.valueAsNumber;
    const invalidRange = lowerInput.value !== '' && upperInput.value !== '' && lower > upper;
    upperInput.setCustomValidity(invalidRange ? 'Giá tối đa phải lớn hơn hoặc bằng giá tối thiểu.' : '');
    lowerSlider.value = Number.isFinite(lower) ? clamp(lower) : minimum;
    upperSlider.value = Number.isFinite(upper) ? clamp(upper) : maximum;
    const span = maximum - minimum;
    const start = span ? (Number(lowerSlider.value) - minimum) / span * 100 : 0;
    const end = span ? (Number(upperSlider.value) - minimum) / span * 100 : 100;
    track.style.setProperty('--range-start', start + '%');
    track.style.setProperty('--range-end', end + '%');
  }

  for (const input of [lowerInput, upperInput]) input.addEventListener('input', synchronize);
  for (const slider of [lowerSlider, upperSlider]) {
    slider.addEventListener('input', () => {
      if (Number(lowerSlider.value) > Number(upperSlider.value)) {
        slider.value = slider === lowerSlider ? upperSlider.value : lowerSlider.value;
      }
      lowerInput.value = lowerSlider.value;
      upperInput.value = upperSlider.value;
      synchronize();
    });
  }
  synchronize();
})();
