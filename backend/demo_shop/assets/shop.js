/* StrideShop: a tiny static shop used as the "app under test".
   v1 contains eight planted UX flaws (marked FLAW 1-8). v2 fixes each one. */
(() => {
  const { version, page } = document.body.dataset;
  const flawed = version === 'v1';
  const PRODUCTS = [
    { id: 'road', name: 'Road Running Shoes', price: 3499, code: 'RR-204' },
    { id: 'canvas', name: 'Canvas Sneakers', price: 1999, code: 'CS-118' },
    { id: 'hiking', name: 'Hiking Boots', price: 4599, code: 'HB-330' },
  ];
  const key = (name) => `strideshop-${version}-${name}`;
  const read = (name, fallback) => JSON.parse(localStorage.getItem(key(name)) || 'null') ?? fallback;
  const write = (name, value) => localStorage.setItem(key(name), JSON.stringify(value));
  const cart = () => read('cart', []);
  const total = () => cart().reduce((sum, id) => sum + PRODUCTS.find((p) => p.id === id).price, 0);
  const money = (n) => `₹${Math.round(n).toLocaleString('en-IN')}`;
  const discounted = () => total() * (read('promo', '') === 'SAVE10' ? 0.9 : 1);
  const app = document.getElementById('app');

  function header() {
    const count = cart().length;
    // FLAW 5: the cart is an icon-only link in v1.
    const cartLink = flawed
      ? `<a href="cart.html">🛒 <span>${count}</span></a>`
      : `<a href="cart.html"><span aria-hidden="true">🛒</span> Cart (${count})</a>`;
    document.getElementById('header').innerHTML = `
      <a class="brand" href="./">StrideShop ${version}</a>
      <nav aria-label="Main"><a href="products.html">Shop</a> <a href="signup.html">Sign up</a> ${cartLink}</nav>`;
  }

  const field = (id, label, type = 'text', extra = '') =>
    `<div class="field"><label for="${id}">${label}</label><input id="${id}" name="${id}" type="${type}" ${extra}></div>`;
  const showError = (message) => {
    document.getElementById('error').innerHTML =
      `<p class="error" ${flawed ? '' : 'role="alert"'}>${message}</p>`;
  };

  const pages = {
    home() {
      app.innerHTML = `<h1>Shoes for every run</h1><p>Free delivery on orders above ₹2,000.</p>
        <a class="btn" href="products.html">Browse all products</a>`;
    },
    products() {
      app.innerHTML = `<h1>All products</h1><div class="grid">${PRODUCTS.map((p) => `
        <div class="card"><h2>${p.name}</h2><p>${money(p.price)}</p>
        <a href="product.html?id=${p.id}">View ${p.name}</a></div>`).join('')}</div>`;
    },
    product() {
      const p = PRODUCTS.find((x) => x.id === new URLSearchParams(location.search).get('id')) || PRODUCTS[0];
      // FLAW 8a: jargon "SKU".
      app.innerHTML = `<h1>${p.name}</h1><p>${money(p.price)}</p>
        <p class="muted">${flawed ? 'SKU' : 'Product code'}: ${p.code}</p>
        <button class="btn" type="button" id="add">Add to cart</button><p id="added" role="status"></p>`;
      document.getElementById('add').onclick = () => {
        write('cart', [...cart(), p.id]);
        header();
        document.getElementById('added').textContent = flawed ? 'Added.' : 'Added. Open "Cart" at the top to check out.';
      };
    },
    cart() {
      const items = cart().map((id) => PRODUCTS.find((p) => p.id === id));
      const promo = `<div class="field"><label for="promo">Promo code</label><input id="promo" name="promo"></div>`;
      app.innerHTML = `<h1>Your cart</h1>
        ${items.length ? items.map((p) => `<p class="card">${p.name} · ${money(p.price)}</p>`).join('') : '<p>Your cart is empty.</p>'}
        <p><strong id="total">Total: ${money(discounted())}</strong></p>
        ${flawed ? `<details><summary>Have an offer?</summary>${promo}</details>` /* FLAW 4 */ : promo}
        <p><a class="btn" href="checkout.html">Proceed to checkout</a> <a href="products.html">Continue shopping</a></p>`;
      const input = document.getElementById('promo');
      input.value = read('promo', '');
      input.oninput = () => {
        write('promo', input.value.trim().toUpperCase());
        document.getElementById('total').textContent = `Total: ${money(discounted())}`;
      };
    },
    checkout() {
      const contact = field('email', 'Email address', 'email') + field('fullname', 'Full name');
      const address = field('address', 'Street address') + field('city', 'City') + field('postcode', 'Postcode');
      const delivery = (preselect) => `<fieldset><legend>Delivery speed</legend>
        <label class="choice"><input type="radio" name="delivery" value="standard" ${preselect ? 'checked' : ''}> Standard (3-5 days)</label>
        <label class="choice"><input type="radio" name="delivery" value="express"> Express (1 day)</label></fieldset>`;
      // FLAW 8b: jargon "Tender type".
      const method = (preselect) => `<fieldset><legend>${flawed ? 'Tender type' : 'Payment method'}</legend>
        <label class="choice"><input type="radio" name="method" value="card" ${preselect ? 'checked' : ''}> Debit or credit card</label>
        <label class="choice"><input type="radio" name="method" value="cod"> Cash on delivery</label></fieldset>`;
      // FLAW 2: no <label> for the card number in v1.
      const cardNumber = flawed
        ? `<div class="field"><span>Card number</span><input name="cardnumber" inputmode="numeric"></div>`
        : field('cardnumber', 'Card number (16 digits)', 'text', 'inputmode="numeric"');
      const card = cardNumber + field('expiry', 'Expiry (MM/YY)') + field('cvv', 'CVV (3 digits on the back)', 'password');
      const review = () => `<p class="card">Items: ${cart().length} · To pay: ${money(discounted())}</p>`;

      // FLAW 7: six steps in v1, three in v2.
      const steps = flawed
        ? [['Contact details', contact], ['Delivery address', address], ['Delivery options', delivery(false)],
           [`Tender type`, method(false)], ['Card details', card], ['Review order', review]]
        : [['Your details', contact + address + delivery(true)], ['Payment', method(true) + card], ['Review order', review]];
      let index = 0;

      const render = () => {
        const [title, body] = steps[index];
        const last = index === steps.length - 1;
        // FLAW 1: low-contrast "Pay now" button in v1.
        const button = last
          ? `<button class="btn ${flawed ? 'faint' : ''}" type="submit">Pay now</button>`
          : '<button class="btn" type="submit">Continue</button>';
        app.innerHTML = `<h1>${title}</h1><p class="muted">Step ${index + 1} of ${steps.length}</p>
          <form id="form" novalidate><div id="error"></div>${typeof body === 'function' ? body() : body}${button}</form>`;
        document.getElementById('form').onsubmit = (event) => { event.preventDefault(); submit(event.target, last); };
      };

      const submit = (form, last) => {
        const fields = [...form.querySelectorAll('input:not([type=radio])')];
        const empty = fields.find((i) => !i.value.trim());
        if (empty) {
          // FLAW 3: a vague error in v1.
          return showError(flawed ? 'Invalid input' : `Please fill in: ${empty.labels[0].textContent}.`);
        }
        const radios = [...form.querySelectorAll('input[type=radio]')];
        if (radios.length) {
          for (const name of new Set(radios.map((r) => r.name))) {
            if (!radios.some((r) => r.name === name && r.checked)) {
              return showError(flawed ? 'Invalid input' : 'Please choose one option.');
            }
          }
        }
        const number = form.elements.cardnumber;
        if (number) {
          const digits = flawed ? number.value : number.value.replace(/\s/g, '');
          if (!/^\d{16}$/.test(digits)) {
            return showError(flawed ? 'Invalid input' : 'Card number must be 16 digits. Spaces are allowed.');
          }
        }
        if (last) {
          write('cart', []);
          location.href = 'order-confirmed.html';
          return undefined;
        }
        index += 1;
        return render();
      };

      render();
      newsletterPopup();
    },
    confirmed() {
      app.innerHTML = `<h1>Order confirmed</h1><p>Thank you for your order. A receipt is on its way to your email.</p>
        <a href="./">Back to home</a>`;
    },
    signup() {
      app.innerHTML = `<h1>Create your account</h1><form id="form" novalidate><div id="error"></div>
        ${field('fullname', 'Full name')}${field('email', 'Email address', 'email')}${field('password', 'Password', 'password')}
        <button class="btn" type="submit">Create account</button></form>`;
      document.getElementById('form').onsubmit = (event) => {
        event.preventDefault();
        const empty = [...event.target.querySelectorAll('input')].find((i) => !i.value.trim());
        if (empty) return showError(flawed ? 'Invalid input' : `Please fill in: ${empty.labels[0].textContent}.`);
        app.innerHTML = '<h1>Welcome</h1><p>Account created successfully.</p><a href="products.html">Start shopping</a>';
        return undefined;
      };
    },
  };

  function newsletterPopup() {
    const overlay = document.createElement('div');
    overlay.className = 'overlay';
    // FLAW 6: v1 traps focus, its close "button" is a div, and Escape does nothing.
    const close = flawed
      ? '<div class="x" id="close">×</div>'
      : '<button class="btn secondary" type="button" id="close">Close</button>';
    overlay.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-label="Newsletter offer">
      <h2>Join our newsletter</h2><div class="field"><label for="news">Newsletter email (optional)</label><input id="news"></div>
      <button class="btn" type="button" id="subscribe">Subscribe</button> ${close}</div>`;
    document.body.appendChild(overlay);
    const inside = [...overlay.querySelectorAll('input, button')];
    const dismiss = () => { overlay.remove(); document.removeEventListener('keydown', onKey, true); };
    const onKey = (event) => {
      if (!flawed && event.key === 'Escape') return dismiss();
      if (event.key !== 'Tab') return undefined;
      event.preventDefault();
      const current = inside.indexOf(document.activeElement);
      const step = event.shiftKey ? -1 : 1;
      inside[(current < 0 ? 0 : current + step + inside.length) % inside.length].focus();
      return undefined;
    };
    document.addEventListener('keydown', onKey, true);
    overlay.querySelector('#close').addEventListener('click', dismiss);
  }

  header();
  pages[page]();
})();
