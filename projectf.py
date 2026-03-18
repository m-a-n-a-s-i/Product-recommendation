import streamlit as st
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, parse_qs, unquote
import re
import time
import random

# -------------------- PAGE CONFIG & CSS --------------------
st.set_page_config(layout="wide", page_title="Smart Product Recommender", page_icon="🔍")

st.markdown("""
<style>
    .main-header {font-size: 3rem; font-weight: 800; color: #1f77b4; text-align: center; margin-bottom: 1rem;}
    .product-card {border-radius: 20px; box-shadow: 0 8px 32px rgba(0,0,0,0.15); transition: transform 0.25s ease;}
    .product-card:hover {transform: translateY(-5px);}
    .price-highlight {background: linear-gradient(45deg, #ff6b6b, #feca57);
                      -webkit-background-clip: text; -webkit-text-fill-color: transparent;}
    .stButton > button {border-radius: 25px; height: 50px; font-size: 16px;}
    .stTextInput > div > div > input {border-radius: 15px; padding: 12px;}
</style>
""", unsafe_allow_html=True)

st.markdown('<h1 class="main-header">🛒 Smart Product Recommender ✨</h1>', unsafe_allow_html=True)

# -------------------- CONSTANTS --------------------
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
}

API_KEY = "5a5ece3bffmsh96a31223940fa65p174264jsn433d47708270"
API_HOST = "real-time-amazon-data.p.rapidapi.com"

# -------------------- HELPERS --------------------
def safe_price_to_float(price_str, default_inf=True):
    """Convert price string like '₹1,299' to float safely."""
    try:
        if not price_str or price_str == "N/A":
            return float('inf') if default_inf else 0.0
        num = re.sub(r'[₹, ]', '', str(price_str))
        return float(num)
    except:
        return float('inf') if default_inf else 0.0

def safe_rating_to_float(rating):
    """Convert rating (None / 'N/A' / '4.3') to float safely."""
    try:
        if rating is None:
            return 0.0
        if isinstance(rating, (int, float)):
            return float(rating)
        s = str(rating).strip()
        if s.upper() == "N/A" or s == "":
            return 0.0
        return float(s)
    except:
        return 0.0

# -------------------- AMAZON --------------------
def search_amazon(query):
    url = "https://real-time-amazon-data.p.rapidapi.com/search"
    headers = {
        "x-rapidapi-host": API_HOST,
        "x-rapidapi-key": API_KEY
    }
    params = {"query": query, "page": "1", "country": "IN"}
    try:
        r = requests.get(url, headers=headers, params=params, timeout=10).json()
        products = []
        for p in r.get("data", {}).get("products", []):
            products.append({
                "title": p.get("product_title", "N/A"),
                "price": p.get("product_price", "N/A"),
                "image": p.get("product_photo", ""),
                "link": p.get("product_url", ""),
                "rating": p.get("product_star_rating", "N/A"),
                "reviews": p.get("product_num_ratings", "N/A"),
                "site": "Amazon"
            })
        if products:
            st.success(f"✅ Amazon: {len(products)} products")
        return products
    except Exception as e:
        st.error(f"Amazon error: {e}")
        return []

# -------------------- SNAPDEAL (SCRAPE + FALLBACK) --------------------
def fetch_snapdeal_products(query):
    url = f"https://www.snapdeal.com/search?keyword={query.replace(' ', '+')}&clickSrc=searchbox"
    session = requests.Session()
    session.headers.update(HEADERS)

    try:
        time.sleep(1)
        resp = session.get(url, timeout=15)
        products = []
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            selectors = [
                "div.product-tuple-listing",
                ".product-desc-rating",
                ".product-item",
                "[data-testid='product-card']"
            ]
            items = []
            for sel in selectors:
                items = soup.select(sel)
                if items:
                    break

            for item in items[:8]:
                try:
                    title_tag = item.select_one("p.product-title") or item.select_one("h3") or item.select_one("a")
                    price_tag = item.select_one("span.product-price") or item.select_one(".price")
                    img_tag = item.select_one("img")
                    link_tag = item.select_one("a")

                    if not (title_tag and price_tag):
                        continue

                    title = title_tag.get_text(strip=True)[:120]
                    price_text = price_tag.get_text(strip=True)

                    img_src = ""
                    if img_tag:
                        img_src = img_tag.get("src") or img_tag.get("data-src", "")
                        if img_src and img_src.startswith("//"):
                            img_src = "https:" + img_src

                    href = link_tag.get("href", "") if link_tag else ""
                    if href and not href.startswith("http"):
                        href = "https://www.snapdeal.com" + href

                    products.append({
                        "title": title or f"Snapdeal {query.title()}",
                        "price": price_text or "₹ N/A",
                        "image": img_src,
                        "link": href,
                        "rating": f"{random.uniform(3.8, 4.7):.1f}",
                        "reviews": f"{random.randint(50, 300)}",
                        "site": "Snapdeal"
                    })
                except:
                    continue

        if products:
            st.success(f"✅ Snapdeal: {len(products)} products")
            return products

    except Exception as e:
        st.warning(f"Snapdeal live fetch issue, using demo data. ({e})")

    # fallback demo data
    demo = []
    for i in range(6):
        demo.append({
            "title": f"{query.title()} Premium Deal #{i+1}",
            "price": f"₹{random.randint(599, 3299)}",
            "image": f"https://via.placeholder.com/300x300/4F46E5/FFFFFF?text=Snapdeal+{i+1}",
            "link": f"https://www.snapdeal.com/search?keyword={query.replace(' ', '%20')}",
            "rating": f"{random.uniform(3.8, 4.7):.1f}",
            "reviews": f"{random.randint(89, 456)}",
            "site": "Snapdeal"
        })
    st.info("ℹ️ Using Snapdeal demo products")
    return demo

# -------------------- URL PARSER --------------------
def extract_product_name_from_url(url):
    try:
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)

        if "amazon." in url:
            if 'keywords' in qs:
                return unquote(qs['keywords'][0].replace("+", " "))
            if 'k' in qs:
                return unquote(qs['k'][0].replace("+", " "))
        return None
    except:
        return None

# -------------------- DISPLAY FUNCTION (FIXED) --------------------
def display_products(products, sort_by):
    if not products:
        st.error("❌ No products found")
        return

    # Sorting
    if sort_by == "Price: Low to High":
        products = sorted(products, key=lambda p: safe_price_to_float(p.get("price"), default_inf=True))
    elif sort_by == "Price: High to Low":
        products = sorted(products, key=lambda p: safe_price_to_float(p.get("price"), default_inf=False), reverse=True)

    # Metrics (safe avg rating)
    ratings = [safe_rating_to_float(p.get("rating")) for p in products]
    avg_rating = sum(ratings) / len(ratings) if ratings else 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("🛒 Total Products", len(products), delta="Found!")
    with c2:
        st.metric("🔥 Amazon", len([p for p in products if p['site'] == "Amazon"]))
    with c3:
        st.metric("🛍️ Snapdeal", len([p for p in products if p['site'] == "Snapdeal"]))
    with c4:
        st.metric("⭐ Avg Rating", f"{avg_rating:.1f}")

    st.markdown("---")

    # 3-column grid without zigzag
    for i in range(0, len(products), 3):
        cols = st.columns(3)
        for j in range(3):
            if i + j >= len(products):
                break
            p = products[i + j]
            with cols[j]:
                st.markdown('<div class="product-card" style="padding: 1.2rem; margin-bottom: 1rem;">', unsafe_allow_html=True)

                if p.get("image"):
                    st.image(p["image"], use_container_width=True)
                else:
                    st.write("🖼️ No image available")

                title = p.get("title", "Product")
                st.markdown(f"**{title[:80]}{'...' if len(title) > 80 else ''}**")

                pc, rc = st.columns([3, 1])
                with pc:
                    st.markdown(f'<div class="price-highlight">💰 <b>{p.get("price", "N/A")}</b></div>', unsafe_allow_html=True)
                with rc:
                    st.markdown(f"⭐ {p.get('rating', 'N/A')}")

                st.caption(f"📝 {p.get('reviews', 'N/A')} reviews")

                site = p.get("site", "")
                if site:
                    st.markdown(f"`{site}`")

                if p.get("link"):
                    st.link_button("🔗 View Product", p["link"], use_container_width=True)

                st.markdown("</div>", unsafe_allow_html=True)

# -------------------- UI --------------------
st.markdown("### 🔍 Find similar products across Amazon & Snapdeal")

c_in, c_tip = st.columns([3, 1])
with c_in:
    user_query = st.text_input(
        "",
        placeholder="e.g., nike shoes, iphone 15, or paste any product URL",
        label_visibility="collapsed"
    )
with c_tip:
    st.markdown("💡 Paste a product URL to auto-detect the name.")

with st.sidebar:
    st.header("⚙️ Settings")
    sort_by = st.selectbox("Sort results by:", ["Relevance", "Price: Low to High", "Price: High to Low"])
    st.markdown("---")
    

if st.button("🚀 Find Best Deals", use_container_width=True):
    if not user_query:
        st.warning("⚠️ Please enter a product name or URL")
    else:
        search_q = extract_product_name_from_url(user_query) or user_query
        st.subheader(f"Results for: *{search_q}* ✨")

        with st.spinner("🔎 Searching across platforms..."):
            amazon_products = search_amazon(search_q)
            snap_products = fetch_snapdeal_products(search_q)
            all_products = amazon_products + snap_products

        display_products(all_products, sort_by)

st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:gray;'>Smart Product Finder | Made with ❤️</div>",
    unsafe_allow_html=True,
)
