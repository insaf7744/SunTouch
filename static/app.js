// Нативные диалоги поддерживают Escape и удерживают фокус внутри окна.
function openModal(id, button) {
  const dialog = document.getElementById(id);
  if (id === 'edit-task') {
    const form = dialog.querySelector('form');
    form.action = button.dataset.url;
    form.elements.task.value = button.dataset.task;
    form.elements.due.value = button.dataset.date;
  }
  dialog.showModal();
  dialog.querySelector('input:not([type=hidden]), select, textarea')?.focus();
}
document.querySelectorAll('[data-open]').forEach((button) => {
  button.onclick = () => openModal(button.dataset.open, button);
});
document.querySelectorAll('[data-close]').forEach((button) => {
  button.onclick = () => button.closest('dialog').close();
});
document.addEventListener('keydown', (event) => {
  if ((event.metaKey || event.ctrlKey) && event.code === 'KeyK') {
    event.preventDefault();
    if (!document.querySelector('dialog[open]')) openModal('search');
  }
});
document.querySelectorAll('[data-confirm]').forEach((form) => {
  form.onsubmit = (event) => {
    event.preventDefault();
    document.querySelector('#question').textContent = form.dataset.confirm;
    document.querySelector('#accept').onclick = () => {
      document.querySelector('#confirm').close();
      form.submit();
    };
    document.querySelector('#confirm').showModal();
  };
});
document.querySelectorAll('.toast').forEach((toast) => {
  const duration = toast.querySelector('button') ? 6500 : 2100;
  setTimeout(() => toast.remove(), duration);
});
document.querySelectorAll('button[aria-label]').forEach((button) => {
  if (!button.title) button.title = button.getAttribute('aria-label');
});

// При смене круга учитываем и запрос, который ещё не отправили через Enter.
const filter = document.querySelector('.filter');
if (filter) {
  const active = document.querySelector('.tabs a[aria-current]');
  if (active)
    active.parentElement.scrollLeft = active.offsetLeft - active.parentElement.offsetLeft - 16;
  filter.elements.q.oninput = () => {
    document.querySelectorAll('.tabs a').forEach((link) => {
      const url = new URL(link.href);
      const query = filter.elements.q.value.trim();
      if (query) url.searchParams.set('q', query);
      else url.searchParams.delete('q');
      link.href = url.href;
    });
  };
  filter.elements.q.onsearch = () => {
    if (!filter.elements.q.value && new URL(location.href).searchParams.has('q'))
      filter.requestSubmit();
  };
}

const pathForm = document.querySelector('.path-form');
if (pathForm) {
  // Источник определяет и форму создания связи, и текущую окрестность.
  pathForm.elements.focus.onchange = (event) => {
    const anchor = window.matchMedia('(max-width:860px)').matches ? '#choices' : '';
    location.assign('/graph?focus=' + event.target.value + anchor);
  };
  pathForm.elements.end.onchange = (event) => {
    if (!new URL(location.href).searchParams.has('end')) return;
    if (event.target.value) pathForm.requestSubmit();
    else location.assign('/graph?focus=' + pathForm.elements.focus.value);
  };
}

// Не оставляем на экране старые результаты после навигации через кэш браузера.
window.addEventListener('pageshow', (event) => {
  if (event.persisted && !document.getElementById('contact-form')) location.reload();
});
