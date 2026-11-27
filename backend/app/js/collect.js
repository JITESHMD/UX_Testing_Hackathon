() => {
  const clean = (value, max = 120) => (value || '').replace(/\s+/g, ' ').trim().slice(0, max);
  const isVisible = (el) => {
    if (el.checkVisibility && !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) return false;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 1 || rect.height <= 1) return false;
    // Closed slide-out menus sit beside the page, or are marked hidden.
    if (rect.right <= 0 || rect.left >= Math.max(window.innerWidth, document.documentElement.scrollWidth)) return false;
    return !el.closest('[aria-hidden="true"],[inert]');
  };
  const labelText = (el) => {
    const ids = el.getAttribute('aria-labelledby');
    if (ids) return ids.split(/\s+/).map((id) => document.getElementById(id)?.innerText || '').join(' ');
    if (el.labels && el.labels.length) {
      return [...el.labels].map((label) => {
        const copy = label.cloneNode(true);
        copy.querySelectorAll('input,select,textarea').forEach((n) => n.remove());
        return copy.textContent;
      }).join(' ');
    }
    return '';
  };
  const accessibleName = (el) => {
    const tag = el.tagName.toLowerCase();
    const aria = el.getAttribute('aria-label') || labelText(el);
    if (aria) return clean(aria);
    if (tag === 'input' && ['submit', 'button', 'reset'].includes(el.type)) return clean(el.value);
    if (['input', 'select', 'textarea'].includes(tag)) return clean(el.placeholder || el.title);
    const alt = [...el.querySelectorAll('img[alt]')].map((i) => i.alt).join(' ');
    return clean(el.innerText || alt || el.title);
  };
  const roleOf = (el) => {
    const explicit = el.getAttribute('role');
    if (explicit) return explicit;
    const tag = el.tagName.toLowerCase();
    if (tag === 'a') return 'link';
    if (tag === 'button' || tag === 'summary') return 'button';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      if (el.type === 'checkbox') return 'checkbox';
      if (el.type === 'radio') return 'radio';
      if (['submit', 'button', 'reset', 'image'].includes(el.type)) return 'button';
      return 'textbox';
    }
    return 'button';
  };

  const dialog = [...document.querySelectorAll('dialog[open],[role="dialog"],[role="alertdialog"],[aria-modal="true"]')].find(isVisible);
  const selector = 'a[href],button,input:not([type="hidden"]),select,textarea,summary,[role="button"],[role="link"],[role="checkbox"],[role="tab"],[role="menuitem"],[onclick]';
  let next = Number(document.documentElement.getAttribute('data-uxa-next') || 1);
  const elements = [];

  // Controls wired up from JavaScript have no attribute; the pointer cursor is how users spot them.
  const pointerOnly = [...document.querySelectorAll('body div, body span, body img, body i, body svg, body li')].filter((el) =>
    getComputedStyle(el).cursor === 'pointer' && getComputedStyle(el.parentElement).cursor !== 'pointer'
    && !el.closest(selector + ',label') && !el.querySelector(selector));
  const found = [...new Set([...document.querySelectorAll(selector), ...pointerOnly])]
    .sort((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1));

  for (const el of found) {
    if (!isVisible(el)) continue;
    let uid = el.getAttribute('data-uxa-id');
    if (!uid) { uid = String(next++); el.setAttribute('data-uxa-id', uid); }
    const tag = el.tagName.toLowerCase();
    const rect = el.getBoundingClientRect();
    const inViewport = rect.top < window.innerHeight && rect.bottom > 0 && rect.left < window.innerWidth && rect.right > 0;
    let obscured = false;
    if (inViewport) {
      const x = Math.min(Math.max(rect.left + rect.width / 2, 0), window.innerWidth - 1);
      const y = Math.min(Math.max(rect.top + rect.height / 2, 0), window.innerHeight - 1);
      const top = document.elementFromPoint(x, y);
      obscured = !!top && top !== el && !el.contains(top) && !top.contains(el) && !(el.labels && [...el.labels].some((l) => l.contains(top)));
    }
    const name = accessibleName(el);
    const isField = ['input', 'select', 'textarea'].includes(tag) && !['submit', 'button', 'reset'].includes(el.type);
    const visibleLetters = (el.innerText || el.value || '').replace(/[^\p{L}]/gu, '');
    const form = el.closest('form');
    elements.push({
      uid, tag, role: roleOf(el), name,
      test_id: clean(el.getAttribute('data-test') || el.getAttribute('data-testid') || '', 80),
      type: clean(el.getAttribute('type'), 30),
      input_name: clean(el.getAttribute('name') || el.id, 60),
      autocomplete: clean(el.getAttribute('autocomplete'), 40),
      placeholder: clean(el.getAttribute('placeholder')),
      value: isField && el.type !== 'password' ? clean(el.value) : '',
      href: tag === 'a' ? el.href : '',
      options: tag === 'select' ? [...el.options].filter((o) => o.value).map((o) => clean(o.text, 60)).slice(0, 20) : [],
      labelled: !isField || !!(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || (el.labels && el.labels.length)),
      icon_only: !isField && ['button', 'link'].includes(roleOf(el)) && visibleLetters.length < 2,
      in_viewport: inViewport,
      width: Math.round(rect.width),
      height: Math.round(rect.height),
      font_size: Math.round(parseFloat(getComputedStyle(el).fontSize) * 10) / 10,
      disabled: !!el.disabled,
      required: !!el.required || el.getAttribute('aria-required') === 'true',
      checked: !!el.checked,
      obscured,
      in_dialog: !!dialog && dialog.contains(el),
      in_nav: !!el.closest('nav,header,[role="navigation"]'),
      toggles_section: tag === 'summary' || el.hasAttribute('aria-expanded'),
      in_form: !!form,
      is_submit: !!form && ((tag === 'button' && el.type === 'submit') || (tag === 'input' && el.type === 'submit')),
    });
    if (elements.length >= 150) break;
  }
  document.documentElement.setAttribute('data-uxa-next', String(next));

  const texts = (query, max) => [...document.querySelectorAll(query)].filter(isVisible).map((n) => clean(n.innerText, 200)).filter(Boolean).slice(0, max);
  return {
    url: location.href,
    title: clean(document.title),
    headings: texts('h1,h2,h3', 20),
    screen_title: texts('h1,h2', 1)[0] || texts('[data-test="title"],[class~="title"],[class*="page-title"],[class*="page_title"]', 5).find((t) => t.length <= 60) || '',
    landmarks: [...new Set([...document.querySelectorAll('header,nav,main,aside,footer')].map((n) => n.tagName.toLowerCase()))],
    text: clean(document.body ? document.body.innerText : '', 4000),
    alerts: [...new Set(texts('[role="alert"],.error,.error-message,.field-error,.form-error,.invalid-feedback', 10))],
    collapsed_sections: [...document.querySelectorAll('details:not([open])')].map((d) => clean(d.textContent, 200)).slice(0, 10),
    dialog_open: !!dialog,
    elements,
  };
}
