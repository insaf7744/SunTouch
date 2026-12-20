// Сразу показываем ошибки и не отправляем файл, если нужно исправить другое поле.
const editor = document.querySelector('#contact-form');
const fields = editor.elements;
const file = fields.namedItem('photo');
const preview = editor.querySelector('.preview');
const clearPhoto = document.querySelector('#clear-photo');
const photoError = document.querySelector('#photo-error');
const existing = JSON.parse(document.querySelector('#known-contacts').textContent);
const match = document.querySelector('#match');
const phoneKey = (value) => value.replace(/\D/g, '').replace(/^8(\d{10})$/, '7$1');
let objectUrl;

function showMatch() {
  const number = phoneKey(fields.phone.value);
  const email = fields.email.value.trim().toLowerCase();
  const person = existing.find((p) => phoneKey(p.phone) === number || p.email.toLowerCase() === email);
  match.hidden = !person;
  if (!person) return;
  const link = document.createElement('a');
  link.href = '/contacts/' + person.id;
  link.target = '_blank';
  link.textContent = person.name + ' ↗';
  const what = phoneKey(person.phone) === number ? 'Такой телефон' : 'Такая почта';
  match.replaceChildren(
    what + ' уже есть у контакта ',
    link,
    '. Проверьте, нужна ли отдельная карточка.',
  );
}

function validate(input) {
  const key = input.name;
  let error = '';
  if (!input.value.trim())
    error = { name: 'Введите имя.', phone: 'Введите телефон.', email: 'Введите почту.' }[key];
  else if (key === 'phone') {
    const value = input.value
      .trim()
      .replace(/\s+/g, ' ')
      .replace(/[‐‑‒–—−]/g, '-');
    if (
      !/^\+?[0-9() .-]+$/.test(value) ||
      !/^\d{7,15}$/.test(phoneKey(value)) ||
      /[()]/.test(value.replace(/\([0-9 ]+\)/g, ''))
    )
      error = 'Проверьте скобки и номер. Нужно от 7 до 15 цифр.';
  } else if (key === 'email') {
    const address = input.value.trim();
    if (
      input.validity.typeMismatch ||
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(address) ||
      address.includes('..') ||
      address.startsWith('.') ||
      address.includes('.@') ||
      address.split('@')[0].length > 64
    )
      error = 'Укажите адрес вида name@example.org.';
  }
  const message = document.getElementById(key + '-error');
  message.textContent = error;
  message.hidden = !error;
  input.setAttribute('aria-invalid', String(!!error));
  return !error;
}

for (const key of ['name', 'phone', 'email']) {
  const input = fields.namedItem(key);
  input.onblur = () => validate(input);
  input.oninput = () => {
    if (input.getAttribute('aria-invalid') === 'true') validate(input);
    showMatch();
  };
}

function clearPreview() {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  preview.querySelector('.upload')?.remove();
  photoError.hidden = true;
  file.value = '';
  clearPhoto.hidden = !preview.querySelector('.avatar');
}
file.onchange = () => {
  const data = file.files[0];
  if (!data) return clearPreview();
  const reject = (message) => {
    clearPreview();
    clearPhoto.hidden = false;
    photoError.hidden = false;
    photoError.textContent = message + ' Нажмите ×, чтобы продолжить без замены фото.';
  };
  if (data.size > 5 * 1024 * 1024) return reject('Файл больше 5 МБ. Выберите другое фото.');
  if (!['image/jpeg', 'image/webp', 'image/png'].includes(data.type))
    return reject('Выберите фото в формате JPEG, PNG или WebP.');
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  preview.querySelector('.upload')?.remove();
  const image = new Image();
  image.className = 'upload';
  image.alt = '';
  image.onload = () => {
    if (file.files[0] === data && image.naturalWidth * image.naturalHeight > 20000000)
      reject('Выберите фото до 20 мегапикселей.');
  };
  image.onerror = () => {
    if (file.files[0] === data) reject('Не удалось прочитать фото. Выберите другой файл.');
  };
  image.src = objectUrl = URL.createObjectURL(data);
  preview.append(image);
  photoError.hidden = true;
  clearPhoto.hidden = false;
};
clearPhoto.onclick = () => {
  if (file.files.length || !photoError.hidden) return clearPreview();
  preview.querySelector('.avatar')?.remove();
  preview.textContent = '—';
  fields.remove_photo.disabled = false;
  clearPreview();
};

editor.noValidate = true;
if (!photoError.hidden) clearPhoto.hidden = false;
editor.onsubmit = (event) => {
  const invalid = ['name', 'phone', 'email']
    .map((key) => fields.namedItem(key))
    .filter((input) => !validate(input));
  if (!photoError.hidden || invalid.length || !editor.querySelector('button.primary')) {
    event.preventDefault();
    if (!photoError.hidden) file.focus();
    else invalid[0]?.focus();
  }
};
showMatch();

// Предупреждение браузера при случайном уходе с изменённой формы.
let dirty = false;
editor.addEventListener('input', () => {
  dirty = true;
});
editor.addEventListener('submit', (event) => {
  if (!event.defaultPrevented) dirty = false;
});
window.addEventListener('beforeunload', (event) => {
  if (dirty) {
    event.preventDefault();
    event.returnValue = '';
  }
});
