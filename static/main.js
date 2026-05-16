let cart = [];

function formatRupiah(value) {
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0
  }).format(value);
}

function toggleNav() {
  const nav = document.getElementById("mainNav");
  if (!nav) return;

  nav.classList.toggle("show");
}

function addToCart(id, name, price, stock, cardElement) {
  const existing = cart.find(item => item.id === id);

  if (existing) {
    if (existing.qty >= stock) {
      alert("Jumlah melebihi stok tersedia.");
      return;
    }
    existing.qty += 1;
  } else {
    cart.push({ id, name, price, stock, qty: 1 });
  }

  if (cardElement) {
    cardElement.classList.add("selected");
    setTimeout(() => {
      cardElement.classList.remove("selected");
    }, 400);
  }

  renderCart();
}

function increaseCart(id) {
  const item = cart.find(product => product.id === id);

  if (!item) return;

  if (item.qty >= item.stock) {
    alert("Jumlah melebihi stok tersedia.");
    return;
  }

  item.qty += 1;

  renderCart();
}

function decreaseCart(id) {
  const item = cart.find(product => product.id === id);

  if (!item) return;

  item.qty -= 1;

  if (item.qty <= 0) {
    cart = cart.filter(product => product.id !== id);
  }

  renderCart();
}

function removeCart(id) {
  cart = cart.filter(product => product.id !== id);

  renderCart();
}

function renderCart() {
  const cartItems = document.getElementById("cartItems");
  const cartTotal = document.getElementById("cartTotal");

  if (!cartItems || !cartTotal) return;

  if (cart.length === 0) {
    cartItems.innerHTML = '<p class="muted">Belum ada produk dipilih.</p>';
    cartTotal.textContent = "Rp0";
    return;
  }

  let total = 0;

  cartItems.innerHTML = cart.map(item => {
    const subtotal = item.price * item.qty;
    total += subtotal;

    return `
      <div class="cart-row">
        <div class="cart-row-top">
          <strong>${escapeHtml(item.name)}</strong>
          <span>${formatRupiah(subtotal)}</span>
        </div>

        <div class="cart-row-controls">
          <button type="button" onclick="decreaseCart(${item.id})">−</button>
          <span>${item.qty}</span>
          <button type="button" onclick="increaseCart(${item.id})">+</button>
          <button type="button" class="remove-cart" onclick="removeCart(${item.id})">hapus</button>
        </div>

        <input type="hidden" name="product_id" value="${item.id}">
        <input type="hidden" name="qty" value="${item.qty}">
      </div>
    `;
  }).join("");

  cartTotal.textContent = formatRupiah(total);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

const checkoutForm = document.getElementById("checkoutForm");

if (checkoutForm) {
  checkoutForm.addEventListener("submit", function(event) {
    if (cart.length === 0) {
      event.preventDefault();
      alert("Pilih minimal satu produk dulu.");
    }
  });
}

document.querySelectorAll(".add-cart-btn").forEach(button => {
  button.addEventListener("click", () => {
    const id = Number(button.dataset.id);
    const name = button.dataset.name;
    const price = Number(button.dataset.price);
    const stock = Number(button.dataset.stock);
    const card = button.closest(".product-card");

    addToCart(id, name, price, stock, card);
  });
});


// =========================
// Product detail gallery modal
// =========================
(function productDetailGalleryModal() {
  const modal = document.getElementById("productDetailModal");
  if (!modal) return;

  const imageEl = document.getElementById("productDetailImage");
  const counterEl = document.getElementById("productDetailCounter");
  const prevBtn = document.getElementById("productDetailPrev");
  const nextBtn = document.getElementById("productDetailNext");
  const nameEl = document.getElementById("productDetailName");
  const categoryEl = document.getElementById("productDetailCategory");
  const descriptionEl = document.getElementById("productDetailDescription");
  const priceEl = document.getElementById("productDetailPrice");
  const stockEl = document.getElementById("productDetailStock");

  let gallery = [];
  let currentIndex = 0;

  function normalizeImagePath(value) {
    if (!value) return "";
    if (value.startsWith("http://") || value.startsWith("https://") || value.startsWith("/static/")) {
      return value;
    }
    return `/static/${value}`;
  }

  function renderImage() {
    if (!gallery.length) {
      imageEl.removeAttribute("src");
      counterEl.textContent = "0 / 0";
      prevBtn.style.display = "none";
      nextBtn.style.display = "none";
      return;
    }

    imageEl.src = normalizeImagePath(gallery[currentIndex]);
    counterEl.textContent = `${currentIndex + 1} / ${gallery.length}`;
    const hasManyImages = gallery.length > 1;
    prevBtn.style.display = hasManyImages ? "grid" : "none";
    nextBtn.style.display = hasManyImages ? "grid" : "none";
  }

  function openModal(trigger) {
    try {
      gallery = JSON.parse(trigger.dataset.gallery || "[]");
    } catch (error) {
      gallery = [];
    }

    if (!Array.isArray(gallery) || gallery.length === 0) {
      const img = trigger.querySelector("img");
      gallery = img ? [img.getAttribute("src")] : [];
    }

    currentIndex = 0;
    nameEl.textContent = trigger.dataset.name || "Detail Produk";
    categoryEl.textContent = trigger.dataset.category || "";
    descriptionEl.textContent = trigger.dataset.description || "Belum ada deskripsi produk.";
    priceEl.textContent = trigger.dataset.price || "";
    stockEl.textContent = trigger.dataset.stock ? `Stok: ${trigger.dataset.stock}` : "";
    renderImage();

    modal.classList.add("show");
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("modal-open");
  }

  function closeModal() {
    modal.classList.remove("show");
    modal.setAttribute("aria-hidden", "true");
    document.body.classList.remove("modal-open");
  }

  function showPrev() {
    if (!gallery.length) return;
    currentIndex = (currentIndex - 1 + gallery.length) % gallery.length;
    renderImage();
  }

  function showNext() {
    if (!gallery.length) return;
    currentIndex = (currentIndex + 1) % gallery.length;
    renderImage();
  }

  document.querySelectorAll(".product-detail-trigger").forEach(trigger => {
    trigger.addEventListener("click", () => openModal(trigger));
    trigger.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        openModal(trigger);
      }
    });
  });

  document.querySelectorAll("[data-close-product-modal]").forEach(button => {
    button.addEventListener("click", closeModal);
  });

  prevBtn.addEventListener("click", showPrev);
  nextBtn.addEventListener("click", showNext);

  document.addEventListener("keydown", event => {
    if (!modal.classList.contains("show")) return;
    if (event.key === "Escape") closeModal();
    if (event.key === "ArrowLeft") showPrev();
    if (event.key === "ArrowRight") showNext();
  });
})();
