import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";

import ProductDetails from "../components/ProductDetails";

import { CategoryThumb } from "@ofs/shared/components";
import { useAuth } from "@ofs/shared/auth";
import { listProducts, type Product } from "@ofs/shared/products";
import { useCart, type CartResult } from "../CartContext";

// load products
function useProducts() {

    const [products, setProducts] = useState<Product[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        listProducts().then((result) => {
            if (result.ok) {
                setProducts(result.data);
            } else {
                setError("Could not load products. Check that the backend is running.");
            }
            setLoading(false);
        });
    }, []);

    return { products, loading, error };
}

export default function BrowsePage() {
    const { user } = useAuth();
    const navigate = useNavigate();
    const { products, loading, error } = useProducts();
    const {
        cart,
        quantityOf,
        setQuantity,
        loading: cartLoading,
        error: cartLoadError,
    } = useCart();

    const MAX_ORDER_WEIGHT = 200;

    const remainingWeight = Math.max(
        0,
        MAX_ORDER_WEIGHT - cart.orderWeightLb
    );

    const weightPercentage = Math.min(
        100,
        (cart.orderWeightLb / MAX_ORDER_WEIGHT) * 100
    );

    const [cartError, setCartError] = useState<string | null>(null);
    const [busy, setBusy] = useState(false);
    const [selectedProduct, setSelectedProduct] = useState<Product | null>(
        null,
    );
    const [notice, setNotice] = useState<string | null>(null);

    const [search, setSearch] = useState<string>(""); // searchbar val
    const [category, setCategory] = useState<string>("All"); // current category
    // create categories dynamically
    const categories = ["All", ...new Set(products.map((p) => p.category))];
    // filter by category and search
    const visible = products.filter((product) => {
        const matchesSearch = product.name
            .toLowerCase()
            .includes(search.trim().toLowerCase());
        const matchesCategory =
            category === "All" || product.category === category;
        return matchesSearch && matchesCategory;
    });

    const cartDisabled = busy || user === undefined || cartLoading || cartLoadError !== null;

    // Both the product popup and preview use this one server-confirmed update.
    async function saveQuantity(
        productId: number,
        quantity: number,
    ): Promise<CartResult> {
        if (!user) {
            navigate("/login", { state: { from: "/browse" } });
            return { ok: false, message: "Please sign in to save your cart." };
        }
        if (busy || cartLoading)
            return {
                ok: false,
                message: "Please wait for your cart to finish updating.",
            };
        if (cartLoadError) return { ok: false, message: cartLoadError };
        setBusy(true);
        setCartError(null);
        setNotice(null);
        try {
            const result = await setQuantity(productId, quantity);
            if (!result.ok) setCartError(result.message);
            else setNotice("Cart updated.");
            return result;
        } finally {
            setBusy(false);
        }
    }

    const handleAdd = async (productId: number) => {
        await saveQuantity(productId, quantityOf(productId) + 1);
    }

    const openProduct = (product: Product) => {
        setCartError(null);
        setNotice(null);
        setSelectedProduct(product);
    }

    return (
        <div className="max-w-5xl mx-auto px-4 py-6">
            {/**banner if user isnt signed in  */}
            {!user && <RegisterBanner />}

            {/** hi user!!! */}
            {user && (
                <p className="mb-1 text-sm text-brand-900/60">
                    Hi {user.name}!
                </p>
            )}

            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <h1 className="font-display text-2xl font-bold">
                    Browse Products
                </h1>
            </div>
            {user && !cartLoading && !cartLoadError && (
                <div className="mb-4 rounded-2xl border border-brand-200 bg-white p-4">
                    <div className="flex items-center justify-between gap-3">
                        <p className="text-sm font-semibold">
                            Current order weight
                        </p>

                        <p className="text-sm font-medium">
                            {cart.orderWeightLb.toFixed(1)} / 200 lb
                        </p>
                    </div>

                    <div className="mt-3 h-2 overflow-hidden rounded-full bg-brand-100">
                        <div
                            className={`h-full rounded-full transition-all ${
                                cart.orderWeightLb >= 200
                                    ? "bg-red-500"
                                    : cart.orderWeightLb >= 180
                                        ? "bg-yellow-500"
                                        : "bg-brand-600"
                            }`}
                            style={{ width: `${weightPercentage}%` }}
                        />
                    </div>

                    <p className="mt-2 text-xs text-brand-900/60">
                        {remainingWeight.toFixed(1)} lb remaining
                    </p>

                    {cart.orderWeightLb >= 180 &&
                        cart.orderWeightLb < 200 && (
                            <div
                                role="status"
                                className="mt-3 rounded-xl border border-yellow-200 bg-yellow-50 p-3 text-sm text-yellow-800"
                            >
                                Your order is approaching the 200 lb
                                weight limit.
                            </div>
                        )}

                    {cart.orderWeightLb >= 200 && (
                        <div
                            role="alert"
                            className="mt-3 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700"
                        >
                            Maximum order weight reached. Remove items
                            before adding more products.
                        </div>
                    )}
                </div>
            )}

            <div>
                <section className="min-w-0" aria-label="Product catalog">
                    <input
                        type="search"
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        placeholder="Search products"
                        aria-label="Search products"
                        className="w-full sm:w-72 mb-4 border border-brand-200 rounded-full px-4 py-2 text-sm focus:ring-2 focus:ring-brand-500 focus:border-brand-500 outline-none transition"
                    />

                    {categories.length > 2 && (
                        <div className="flex flex-wrap gap-2 mb-4">
                            {categories.map((c) => (
                                <button
                                    key={c}
                                    onClick={() => setCategory(c)}
                                    aria-pressed={c === category}
                                    className={`px-3 py-1.5 rounded-full text-sm font-medium cursor-pointer ${c === category
                                        ? "bg-brand-600 text-white"
                                        : "bg-brand-50 text-brand-700 hover:bg-brand-100"
                                        }`}
                                >
                                    {c}
                                </button>
                            ))}
                        </div>
                    )}

                    {loading && <p className="text-brand-900/60">Loading…</p>}
                    {error && (
                        <p role="alert" className="text-sm text-red-600">
                            {error}
                        </p>
                    )}
                    {!loading && !error && products.length === 0 && (
                        <p className="text-brand-900/60">
                            No products available.
                        </p>
                    )}
                    {!loading &&
                        !error &&
                        products.length > 0 &&
                        visible.length === 0 && (
                            <p className="text-brand-900/60">
                                No products match your search.
                            </p>
                        )}

                    {cartError && (
                        <div
                            role="alert"
                            className="sticky top-16 z-20 mb-4 flex items-start justify-between gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 shadow-sm"
                        >
                            <div>
                                <p className="font-semibold">
                                    Unable to update cart
                                </p>

                                <p className="mt-1">
                                    {cartError}
                                </p>
                            </div>

                            <button
                                type="button"
                                aria-label="Dismiss cart warning"
                                onClick={() => setCartError(null)}
                                className="font-semibold text-red-700"
                            >
                                ×
                            </button>
                        </div>
                    )}
                    {notice && (
                        <p
                            role="status"
                            className="mb-4 text-sm text-brand-700"
                        >
                            {notice}
                        </p>
                    )}

                    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
                        {visible.map((p) => (
                            <ProductTile
                                key={p.id}
                                product={p}
                                quantityInCart={quantityOf(p.id)}
                                exceedsWeightLimit={
                                    !!user &&
                                    !cartLoading &&
                                    !cartLoadError &&
                                    cart.orderWeightLb + p.weightLb > MAX_ORDER_WEIGHT + 0.000001
                                }
                                disabled={cartDisabled}
                                onAdd={handleAdd}
                                onOpen={() => openProduct(p)}
                            />
                        ))}
                    </div>
                </section>
            </div>

            {selectedProduct && (
                <ProductDetails
                    key={selectedProduct.id}
                    product={selectedProduct}
                    quantityInCart={user ? quantityOf(selectedProduct.id) : 0}
                    busy={busy}
                    signedIn={!!user}
                    sessionLoading={user === undefined}
                    cartLoading={cartLoading}
                    cartError={cartLoadError}
                    onSave={saveQuantity}
                    onClose={() => setSelectedProduct(null)}
                />
            )}
        </div>
    );
}


// show banner if user isn't logged in
function RegisterBanner() {
    return (
        <div className="mb-4 rounded-2xl bg-brand-50 p-4 text-sm text-brand-900/80">
            New here?{" "}
            <Link to="/register" className="font-medium text-brand-700 underline">
                Create an account
            </Link>{" "}
            to add items to your cart.
        </div>
    )
}

type ProductTileProps = {
    product: Product;
    quantityInCart?: number;
    exceedsWeightLimit: boolean;
    disabled: boolean;
    onAdd: (productId: number) => Promise<void>;
    onOpen: () => void;
};

const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });

function ProductTile({ product, quantityInCart = 0, exceedsWeightLimit, disabled, onAdd, onOpen }: ProductTileProps) {
    const outOfStock: boolean = product.stock <= 0;

    return (
        <div className={
            `bg-white border border-brand-100 rounded-3xl p-4 flex flex-col gap-2 
            hover:-translate-y-0.5 hover:shadow-md hover:shadow-brand-900/10 transition duration-200
            ${product.stock <= 0 ? "opacity-50 bg-brand-50/50" : ""}`
        }
        >
            <button
                type="button"
                onClick={onOpen}
                aria-label={`View details for ${product.name}`}
                className="flex flex-1 cursor-pointer flex-col gap-2 rounded-2xl text-left focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600"
            >
                {product.imageUrl ? (
                    <img
                        src={product.imageUrl}
                        alt={product.name}
                        loading="lazy"
                        className="w-full aspect-square rounded-2xl object-cover"
                    />
                ) : (
                    <CategoryThumb category={product.category} name={product.name} />
                )}

                <div className="font-medium text-sm leading-snug">
                    {product.name}
                </div>

                <div className="text-xs text-brand-900/50">
                    {product.weightLb} lb · {product.category}
                </div>
            </button>

            {exceedsWeightLimit &&
                !outOfStock &&
                quantityInCart < product.stock && (
                    <p className="rounded-lg bg-red-50 px-2 py-1.5 text-xs font-medium text-red-700">
                        Adding this item would exceed the 200 lb limit.
                    </p>
                )}

            <div className="flex items-center justify-between mt-1">
                <span className="font-semibold">
                    {money.format(product.price)}
                </span>
                {outOfStock ? (
                    <span className="text-xs text-red-600 font-medium">
                        Out of stock
                    </span>
                ) : (
                    <button
                        type="button"
                        disabled={
                            disabled ||
                            quantityInCart >= product.stock ||
                            quantityInCart >= 999
                        }
                        onClick={() => onAdd(product.id)}
                        className="text-xs font-medium bg-brand-600 hover:bg-brand-700 disabled:bg-gray-400 text-white rounded-full px-3 py-1.5"
                    >
                        {quantityInCart > 0
                            ? `In cart (${quantityInCart})`
                            : "Add"}
                    </button>
                )}
            </div>
        </div>
    );
}
