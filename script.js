const products = [
{
    id:1,
    name:"Laptop",
    price:50000,
    category:"Electronics",
    rating:"⭐⭐⭐⭐☆",
    stock:10,
    description:"High-performance laptop.",
    image:"laptop.jpg"
},

{
    id:2,
    name:"Headphones",
    price:2000,
    category:"Accessories",
    rating:"⭐⭐⭐⭐⭐",
    stock:7,
    description:"Wireless headphones.",
    image:"headphones.jpg"
},

{
    id:3,
    name:"Smartphone",
    price:25000,
    category:"Electronics",
    rating:"⭐⭐⭐⭐☆",
    stock:15,
    description:"Powerful smartphone.",
    image:"smartphone.jpg"
},

{
    id:4,
    name:"Watch",
    price:3000,
    category:"Wearables",
    rating:"⭐⭐⭐☆☆",
    stock:11,
    description:"Smart wearable watch.",
    image:"watch.jpg"
}
];

// load cart from localStorage OR empty array
let cart = JSON.parse(localStorage.getItem("cart")) || [];

// ✅ normalize old cart data
cart = cart.map(item => ({
    ...item,
    quantity: item.quantity ?? 1
}));

let wishlist = JSON.parse(localStorage.getItem("wishlist")) || [];


const productList = document.getElementById("product-list");
const cartCount = document.getElementById("cart-count");
const cartItems = document.getElementById("cart-items");
const totalPrice = document.getElementById("total-price");

// show products
function displayProducts() {
    productList.innerHTML = "";

    products.forEach(product => {

        const div = document.createElement("div");
        div.classList.add("product");

        div.innerHTML = `
            <img src="${product.image}" alt="${product.name}" class="product-img">

            <h3>${product.name}</h3>

            <p>${product.rating}</p>

            <p>₹${product.price}</p>

            

            <div class="product-actions">

                <button onclick="addToCart(${product.id})">
                    Add to Cart
                </button>

                <button onclick="addToWishlist(${product.id})">
                    ❤️
                </button>

                <button onclick="showProductDetails(${product.id})">
                    Details
                </button>

            </div>
        `;

        productList.appendChild(div);
    });
}

let discount = 0;


// add to cart
function addToCart(id) {

    const item = products.find(
        p => p.id === id
    );

    if (item.stock <= 0) {

        showToast("Out of Stock ❌");

        return;
    }

    const existing =
        cart.find(c => c.id === id);

    if (existing) {

        existing.quantity++;

    } else {

        cart.push({
            ...item,
            quantity: 1
        });
    }

    item.stock--;

    saveCart();
    updateCart();

    displayProducts();

    showToast("Added to Cart ✅");
}

// remove item
function removeFromCart(index) {
    cart.splice(index, 1);

    saveCart();
    updateCart();
}

// save cart in localStorage
function saveCart() {
    localStorage.setItem("cart", JSON.stringify(cart));
}

// update UI
function updateCart() {
    cartCount.innerText = cart.reduce((sum, item) => sum + (item.quantity || 0), 0);

    cartItems.innerHTML = "";

    let total = 0;

    cart.forEach((item, index) => {
        const qty = item.quantity || 1;
        total += item.price * qty;

        const div = document.createElement("div");
        div.classList.add("cart-item");

        div.innerHTML = `
            <span>${item.name} - ₹${item.price} × ${qty}</span>
            <div>
                <button onclick="decreaseQty(${index})">-</button>
                <button onclick="increaseQty(${index})">+</button>
                <button class="remove-btn" onclick="removeFromCart(${index})">X</button>
            </div>
        `;

        cartItems.appendChild(div);
    });

    const finalTotal =
    total - (total * discount / 100);

totalPrice.innerText =
    finalTotal.toFixed(2);  

    localStorage.setItem("cart", JSON.stringify(cart));
}



const searchInput = document.getElementById("search");

searchInput.addEventListener("input", function () {
    const value = this.value.toLowerCase();

    const filtered = products.filter(p =>
        p.name.toLowerCase().includes(value)
    );

    renderFilteredProducts(filtered);
});

function renderFilteredProducts(list) {

    productList.innerHTML = "";

    list.forEach(product => {

        const div = document.createElement("div");
        div.classList.add("product");

        div.innerHTML = `
            <img src="${product.image}" class="product-img">

            <h3>${product.name}</h3>

            <p>${product.rating}</p>

            <p>₹${product.price}</p>

        

            <div class="product-actions">

                <button onclick="addToCart(${product.id})">
                    Add to Cart
                </button>

                <button onclick="addToWishlist(${product.id})">
                    ❤️
                </button>

                <button onclick="showProductDetails(${product.id})">
                    Details
                </button>

            </div>
        `;

        productList.appendChild(div);
    });
}

function increaseQty(index) {
    cart[index].quantity++;
    saveCart();
    updateCart();
}

function decreaseQty(index) {
    cart[index].quantity--;

    if (cart[index].quantity <= 0) {
        cart.splice(index, 1);
    }

    saveCart();
    updateCart();
}

function showToast(message) {
    const toast = document.getElementById("toast");

    toast.innerText = message;
    toast.style.display = "block";

    setTimeout(() => {
        toast.style.display = "none";
    }, 1500);
}

function toggleCart() {
    document
        .getElementById("cart-sidebar")
        .classList.toggle("active");
}

function clearCart() {
    cart = [];

    saveCart();
    updateCart();

    showToast("Cart Cleared 🗑️");
}

const checkoutBtn = document.getElementById("checkout-btn");

if (checkoutBtn) {
    checkoutBtn.addEventListener("click", () => {

        if (cart.length === 0) {
            showToast("Cart is empty!");
            return;
        }

        cart = [];
        saveCart();

        window.location.href = "checkout.html";
    });
}
const categoryFilter = document.getElementById("category-filter");

categoryFilter.addEventListener("change", function () {

    const selected = this.value;

    if (selected === "All") {
        renderFilteredProducts(products);
        return;
    }

    const filtered = products.filter(product =>
        product.category === selected
    );

    renderFilteredProducts(filtered);
});

const sortProducts = document.getElementById("sort-products");

sortProducts.addEventListener("change", function () {

    let sortedProducts = [...products];

    switch(this.value) {

        case "low-high":
            sortedProducts.sort((a, b) => a.price - b.price);
            break;

        case "high-low":
            sortedProducts.sort((a, b) => b.price - a.price);
            break;

        case "name":
            sortedProducts.sort((a, b) =>
                a.name.localeCompare(b.name)
            );
            break;

        default:
            sortedProducts = [...products];
    }

    renderFilteredProducts(sortedProducts);
});

function updateWishlistCount() {

    const count =
        document.getElementById("wishlist-count");

    count.innerText = wishlist.length;
}

function addToWishlist(id) {

    const product = products.find(p => p.id === id);

    const exists = wishlist.find(item => item.id === id);

    if (exists) {
        showToast("Already in Wishlist ❤️");
        return;
    }

    wishlist.push(product);

    localStorage.setItem("wishlist", JSON.stringify(wishlist));

    updateWishlistCount(); // <-- add this

    showToast("Added to Wishlist ❤️");
}

displayProducts();
updateCart();
updateWishlistCount();

function toggleWishlist() {
    document
        .getElementById("wishlist-sidebar")
        .classList.toggle("active");

    renderWishlist();
}

function renderWishlist() {

    const wishlistItems = document.getElementById("wishlist-items");

    wishlistItems.innerHTML = "";

    if (wishlist.length === 0) {
        wishlistItems.innerHTML = "<p>No items in wishlist ❤️</p>";
        return;
    }

    wishlist.forEach((item, index) => {

        const div = document.createElement("div");

        div.classList.add("cart-item");

        div.innerHTML = `
            <div>
                <h4>${item.name}</h4>
                <p>₹${item.price}</p>

                <button onclick="moveToCart(${index})">
                    Add to Cart
                </button>

                <button onclick="removeWishlistItem(${index})">
                    Remove
                </button>
            </div>
        `;

        wishlistItems.appendChild(div);
    });
}


function removeWishlistItem(index) {

    wishlist.splice(index, 1);

    localStorage.setItem(
        "wishlist",
        JSON.stringify(wishlist)
    );

    updateWishlistCount();

    renderWishlist();

    showToast("Removed from Wishlist");
}



function moveToCart(index) {

    const item = wishlist[index];

    const existing = cart.find(c => c.id === item.id);

    if (existing) {
        existing.quantity += 1;
    } else {
        cart.push({
            ...item,
            quantity: 1
        });
    }

    wishlist.splice(index, 1);

    localStorage.setItem(
        "wishlist",
        JSON.stringify(wishlist)
    );

    saveCart();

    updateCart();
    updateWishlistCount();
    renderWishlist();

    showToast("Moved to Cart 🛒");
}





function applyCoupon() {

    const coupon =
        document.getElementById("coupon-code")
        .value
        .trim()
        .toUpperCase();

    if (coupon === "SAVE10") {

        discount = 10;

        document.getElementById(
            "discount-info"
        ).innerText =
            "10% Discount Applied ✅";

        showToast("SAVE10 Applied");

    } else if (coupon === "SAVE20") {

        discount = 20;

        document.getElementById(
            "discount-info"
        ).innerText =
            "20% Discount Applied ✅";

        showToast("SAVE20 Applied");

    } else {

        discount = 0;

        document.getElementById(
            "discount-info"
        ).innerText =
            "Invalid Coupon ❌";

        showToast("Invalid Coupon");
    }

    updateCart();
}

function showProductDetails(id) {

    const product =
        products.find(p => p.id === id);

    const modalDetails =
        document.getElementById("modal-details");

    modalDetails.innerHTML = `
        <h2>${product.name}</h2>

        <p><strong>Price:</strong> ₹${product.price}</p>

        <p><strong>Category:</strong> ${product.category}</p>

        <p><strong>Rating:</strong> ${product.rating}</p>

        <p>${product.description}</p>

        <button onclick="addToCart(${product.id})">
            Add to Cart
        </button>
    `;

    document.getElementById(
        "product-modal"
    ).style.display = "block";
}

function closeModal() {

    document.getElementById(
        "product-modal"
    ).style.display = "none";
}

