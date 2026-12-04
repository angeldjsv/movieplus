document.querySelectorAll('select[data-star-rating]').forEach(select => {
  const fieldset = document.createElement('fieldset');
  fieldset.className = 'star-picker';
  const legend = document.createElement('legend');
  legend.className = 'visually-hidden'; legend.textContent = 'Puntuación de media a cinco estrellas';
  fieldset.append(legend);
  const output = document.createElement('p'); output.className = 'rating-value'; output.setAttribute('aria-live', 'polite');
  const group = document.createElement('div'); group.className = 'star-options'; fieldset.append(group, output);
  const options = [...select.options].filter(option => option.value);
  const paint = value => {
    group.querySelectorAll('label').forEach((label, index) => label.classList.toggle('is-active', Number(options[index].value) <= value));
  };
  const selectedText = () => { output.textContent = select.value ? `${Number(select.value).toLocaleString('es')} / 5` : 'Elige tu puntuación · también puedes usar las flechas del teclado'; };
  options.forEach((option, index) => {
    const radio = document.createElement('input');
    radio.type = 'radio'; radio.name = select.name + '-stars'; radio.value = option.value; radio.required = true;
    radio.id = select.id + '-star-' + index; radio.className = 'visually-hidden'; radio.checked = option.value === select.value;
    radio.setAttribute('aria-label', `${Number(option.value).toLocaleString('es')} de 5 estrellas`);
    const label = document.createElement('label'); label.htmlFor = radio.id;
    label.title = radio.getAttribute('aria-label'); label.className = index % 2 ? 'star-half right-half' : 'star-half';
    const star = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    star.setAttribute('viewBox', '0 0 24 24'); star.setAttribute('aria-hidden', 'true');
    const shape = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    shape.setAttribute('d', 'M12 2.4 14.96 8.4 21.58 9.36 16.79 14.03 17.92 20.62 12 17.5 6.08 20.62 7.21 14.03 2.42 9.36 9.04 8.4Z');
    star.append(shape); label.append(star);
    radio.addEventListener('change', () => { select.value = option.value; paint(Number(select.value)); selectedText(); });
    label.addEventListener('mouseenter', () => paint(Number(option.value)));
    group.append(radio, label);
  });
  group.addEventListener('mouseleave', () => paint(Number(select.value)));
  select.hidden = true; select.required = false;
  const originalLabel = document.querySelector(`label[for="${select.id}"]`);
  if (originalLabel) originalLabel.addEventListener('click', () => group.querySelector('input:checked, input').focus());
  select.after(fieldset); paint(Number(select.value)); selectedText();
});
