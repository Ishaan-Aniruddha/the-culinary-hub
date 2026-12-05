"""Responsive Restaurant Menu Card CSS for Desktop, Laptop, and Phone screens."""

RESPONSIVE_CSS = """
<style>
    :root {
        --brand-primary: #b45309;
        --brand-accent: #9a3412;
        --brand-deep: #291711;
        --paper-bg: #fffdf9;
        --page-bg: #f6f1ea;
        --card-border: #e4d8c8;
        --card-border-strong: #d4bfa4;
        --text-main: #1f2937;
        --text-muted: #57534e;
        --veg-green: #15803d;
        --veg-bg: #f0fdf4;
        --veg-border: #bbf7d0;
        --nonveg-red: #dc2626;
        --nonveg-bg: #fef2f2;
        --nonveg-border: #fecaca;
        --cuisine-fg: #0c4a6e;
        --cuisine-bg: #e0f2fe;
        --cuisine-border: #bae6fd;
    }

    /* Warm parchment base behind the 50%-transparency food photo background (no z-index hacks) */
    .stApp {
        background-color: var(--page-bg);
    }

    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background: transparent !important;
    }

    /* Temporary Landing Multi-Food Photo Collage Loading Screen (deleted from DOM via st.empty()) */
    .tch-splash-overlay {
        position: fixed;
        inset: 0;
        z-index: 99999;
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
        background: #1a0f0a;
        pointer-events: none;
    }

    .tch-splash-collage {
        position: absolute;
        inset: 0;
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        grid-template-rows: repeat(3, 1fr);
        gap: 6px;
        padding: 6px;
        background: #1a0f0a;
    }

    .tch-splash-tile {
        position: relative;
        overflow: hidden;
        border-radius: 8px;
        opacity: 0;
        transform: scale(1.07);
        animation: tchTileReveal 0.65s ease-out forwards;
    }

    .tch-splash-tile img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
        filter: saturate(1.12) brightness(0.88);
    }

    .tch-splash-scrim {
        position: absolute;
        inset: 0;
        background: radial-gradient(
            circle at center,
            rgba(20, 10, 6, 0.78) 0%,
            rgba(20, 10, 6, 0.42) 56%,
            rgba(20, 10, 6, 0.68) 100%
        );
    }

    .tch-splash-center {
        position: relative;
        z-index: 2;
        text-align: center;
        padding: 2.15rem 2.85rem;
        border-radius: 22px;
        background: rgba(24, 13, 8, 0.80);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1.5px solid rgba(251, 191, 36, 0.48);
        box-shadow: 0 24px 64px rgba(0, 0, 0, 0.56);
        max-width: 90vw;
        animation: tchCenterRise 0.7s cubic-bezier(0.16, 1, 0.3, 1) forwards;
    }

    .tch-splash-emblem {
        width: 68px;
        height: 68px;
        margin: 0 auto 0.75rem auto;
        border-radius: 18px;
        background: linear-gradient(135deg, rgba(180, 83, 9, 0.52) 0%, rgba(124, 45, 18, 0.72) 100%);
        border: 1.5px solid rgba(253, 230, 138, 0.52);
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    }

    .tch-splash-eyebrow {
        font-size: 0.76rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.28em;
        color: #fcd34d;
        margin-bottom: 0.2rem;
    }

    .tch-splash-title {
        font-family: Georgia, "Times New Roman", serif;
        font-size: clamp(1.95rem, 5vw, 3.2rem);
        font-weight: 700;
        color: #fffbeb;
        margin: 0.15rem 0 0.45rem 0;
        letter-spacing: 0.03em;
        line-height: 1.15;
        text-shadow: 0 4px 18px rgba(0, 0, 0, 0.45);
    }

    .tch-splash-ornament {
        display: flex;
        justify-content: center;
        margin-bottom: 0.55rem;
    }

    .tch-splash-subtitle {
        font-size: 0.92rem;
        color: #ffedd5;
        letter-spacing: 0.04em;
        margin-bottom: 1.15rem;
    }

    .tch-splash-loader-track {
        width: 220px;
        max-width: 72vw;
        height: 4px;
        margin: 0 auto 0.55rem auto;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.16);
        overflow: hidden;
    }

    .tch-splash-loader-fill {
        height: 100%;
        width: 0%;
        border-radius: 999px;
        background: linear-gradient(90deg, #f59e0b 0%, #fde68a 55%, #ea580c 100%);
        animation: tchLoaderSweep 1.3s cubic-bezier(0.25, 0.8, 0.25, 1) forwards;
    }

    .tch-splash-loading-text {
        font-size: 0.76rem;
        text-transform: uppercase;
        letter-spacing: 0.16em;
        color: rgba(254, 243, 199, 0.84);
    }

    @keyframes tchTileReveal {
        from {
            opacity: 0;
            transform: scale(1.07);
        }
        to {
            opacity: 1;
            transform: scale(1);
        }
    }

    @keyframes tchCenterRise {
        from {
            opacity: 0;
            transform: translateY(14px) scale(0.96);
        }
        to {
            opacity: 1;
            transform: translateY(0) scale(1);
        }
    }

    @keyframes tchLoaderSweep {
        0% { width: 0%; }
        65% { width: 78%; }
        100% { width: 100%; }
    }

    @keyframes tchSplashFadeOut {
        0%, 76% {
            opacity: 1;
            visibility: visible;
        }
        100% {
            opacity: 0;
            visibility: hidden;
        }
    }

    /* Hide Streamlit's default Deploy/header bar so our top-right Admin button is never clipped */
    header[data-testid="stHeader"],
    div[data-testid="stToolbar"],
    .stAppDeployButton,
    #MainMenu {
        display: none !important;
    }

    /* Main container spacing */
    .block-container {
        max-width: 1120px;
        padding-top: 1.25rem !important;
        padding-bottom: 3rem;
        padding-left: 1.5rem;
        padding-right: 1.5rem;
    }

    /* Top Hero Banner */
    .menu-hero {
        background: linear-gradient(135deg, #23140e 0%, #6b2510 58%, #b45309 100%);
        color: #ffffff;
        padding: 1.35rem 1.65rem;
        border-radius: 16px;
        margin-bottom: 1.1rem;
        box-shadow: 0 10px 26px rgba(41, 23, 17, 0.16);
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.85rem;
    }

    .menu-hero-brand {
        display: flex;
        align-items: center;
        gap: 0.85rem;
    }

    .menu-hero-icon {
        width: 48px;
        height: 48px;
        border-radius: 12px;
        background: rgba(255, 255, 255, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.24);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }

    .menu-hero-title {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.75rem;
        font-weight: 700;
        margin: 0;
        line-height: 1.2;
        letter-spacing: 0.01em;
    }

    .menu-hero-sub {
        font-size: 0.9rem;
        color: #ffedd5;
        margin: 0.25rem 0 0 0;
    }

    /* Outlet Exact Pinpoint Location Pill directly below Restaurant Name */
    .hero-location-row {
        margin-top: 0.36rem;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.45rem;
    }

    .hero-location-pin {
        display: inline-flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 0.38rem;
        padding: 0.24rem 0.68rem 0.24rem 0.52rem;
        border-radius: 999px;
        background: rgba(255, 247, 237, 0.14);
        border: 1px solid rgba(253, 230, 138, 0.36);
        color: #fffbeb !important;
        text-decoration: none !important;
        font-size: 0.78rem;
        font-weight: 500;
        line-height: 1.3;
        max-width: 100%;
        transition: background 0.18s ease, border-color 0.18s ease, transform 0.18s ease;
    }

    .hero-location-pin:hover {
        background: rgba(255, 247, 237, 0.24);
        border-color: rgba(253, 230, 138, 0.68);
        transform: translateY(-1px);
    }

    .hero-loc-dot {
        width: 7px;
        height: 7px;
        border-radius: 999px;
        background: #fbbf24;
        box-shadow: 0 0 0 3px rgba(251, 191, 36, 0.24);
        flex-shrink: 0;
    }

    .hero-loc-dot-live {
        background: #4ade80;
        box-shadow: 0 0 0 3px rgba(74, 222, 128, 0.28);
        animation: tchLocPulse 2.2s ease-in-out infinite;
    }

    @keyframes tchLocPulse {
        0%, 100% {
            box-shadow: 0 0 0 2px rgba(74, 222, 128, 0.26);
        }
        50% {
            box-shadow: 0 0 0 5px rgba(74, 222, 128, 0.45);
        }
    }

    .hero-loc-icon {
        display: inline-flex;
        align-items: center;
        color: #fde68a;
        flex-shrink: 0;
    }

    .hero-loc-text {
        color: #fffbeb;
        font-weight: 600;
        letter-spacing: 0.01em;
    }

    .hero-loc-meta {
        font-size: 0.7rem;
        font-weight: 600;
        color: #fde68a;
        background: rgba(24, 13, 8, 0.34);
        border: 1px solid rgba(253, 230, 138, 0.28);
        border-radius: 999px;
        padding: 0.06rem 0.44rem;
        white-space: nowrap;
    }

    .hero-loc-ext {
        display: inline-flex;
        align-items: center;
        opacity: 0.85;
        flex-shrink: 0;
    }

    @media (max-width: 768px) {
        .hero-location-pin {
            font-size: 0.74rem;
            padding: 0.24rem 0.56rem 0.24rem 0.46rem;
            border-radius: 12px;
        }
    }

    .menu-hero-stat {
        background: rgba(255, 255, 255, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.28);
        backdrop-filter: blur(6px);
        padding: 0.5rem 0.95rem;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: 600;
        white-space: nowrap;
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
    }

    /* Classic Restaurant Menu Card Header */
    .menu-card-banner {
        text-align: center;
        padding: 1.15rem 1rem 0.95rem 1rem;
        background: rgba(255, 253, 249, 0.92);
        backdrop-filter: blur(8px);
        -webkit-backdrop-filter: blur(8px);
        border: 1px solid var(--card-border-strong);
        border-bottom: 3px double var(--card-border-strong);
        border-radius: 14px;
        margin-bottom: 1.1rem;
        box-shadow: 0 4px 16px rgba(41, 23, 17, 0.08);
    }

    .menu-card-eyebrow {
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.22em;
        color: var(--brand-accent);
        margin-bottom: 0.25rem;
    }

    .menu-card-title {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.7rem;
        font-weight: 700;
        color: var(--brand-deep);
        margin: 0;
        letter-spacing: 0.04em;
    }

    .menu-card-ornament {
        margin-top: 0.45rem;
        display: flex;
        justify-content: center;
    }

    .menu-card-count {
        font-size: 0.84rem;
        color: var(--text-muted);
        margin-top: 0.35rem;
    }

    /* Numbered Category Section Header (1. Starters, 2. Main Course, ...) */
    .mc-category-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        margin: 1.45rem 0 0.75rem 0;
        padding: 0.6rem 0.9rem;
        background: linear-gradient(90deg, rgba(248, 239, 227, 0.95) 0%, rgba(255, 253, 249, 0.93) 100%);
        backdrop-filter: blur(6px);
        -webkit-backdrop-filter: blur(6px);
        border-left: 4px solid var(--brand-accent);
        border-top: 1px solid var(--card-border-strong);
        border-bottom: 1px solid var(--card-border-strong);
        border-right: 1px solid var(--card-border);
        border-radius: 0 10px 10px 0;
        box-shadow: 0 3px 12px rgba(41, 23, 17, 0.08);
    }

    .mc-category-left {
        display: inline-flex;
        align-items: center;
        gap: 0.6rem;
    }

    .mc-category-num {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.2rem;
        font-weight: 700;
        color: var(--brand-accent);
    }

    .mc-category-name {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.24rem;
        font-weight: 700;
        color: var(--brand-deep);
        letter-spacing: 0.03em;
        text-transform: uppercase;
        margin: 0;
    }

    .mc-category-right-hint {
        font-size: 0.74rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        color: #78716c;
    }

    /* Sub-group Header (a. Veg / b. Non-Veg) */
    .mc-subgroup-header {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        margin: 0.85rem 0 0.55rem 0;
        padding: 0.4rem 0.75rem;
        background: rgba(255, 253, 249, 0.90);
        backdrop-filter: blur(6px);
        -webkit-backdrop-filter: blur(6px);
        border: 1px solid var(--card-border);
        border-bottom: 1.5px dashed var(--card-border-strong);
        border-radius: 10px;
    }

    .mc-subgroup-letter {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1rem;
        font-weight: 700;
        color: var(--brand-deep);
    }

    .mc-subgroup-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.38rem;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 700;
    }

    .mc-subgroup-pill.veg {
        color: var(--veg-green);
        background: var(--veg-bg);
        border: 1px solid var(--veg-border);
    }

    .mc-subgroup-pill.nonveg {
        color: var(--nonveg-red);
        background: var(--nonveg-bg);
        border: 1px solid var(--nonveg-border);
    }

    .mc-subgroup-count {
        font-size: 0.78rem;
        color: #78716c;
        margin-left: auto;
    }

    /* Individual Menu Card Dish Row */
    .mc-item {
        display: flex;
        align-items: stretch;
        gap: 1rem;
        padding: 0.35rem 0.15rem 0.45rem 0.15rem;
    }

    /* Grayed-out & unclickable state for Unavailable items */
    .mc-item-unavailable {
        filter: grayscale(100%);
        opacity: 0.5;
        pointer-events: none;
        user-select: none;
        cursor: not-allowed;
        background: #f3f4f6;
        border-radius: 10px;
        padding: 0.5rem;
    }

    .mc-item-unavailable .mc-dish-name,
    .mc-item-unavailable .mc-desc,
    .mc-item-unavailable .mc-price,
    .mc-item-unavailable .mc-cuisine-badge {
        color: #6b7280 !important;
        background: #e5e7eb !important;
        border-color: #d1d5db !important;
    }

    .mc-avail-tag {
        font-size: 0.7rem;
        font-weight: 700;
        padding: 1px 8px;
        border-radius: 999px;
        background: #dcfce7;
        color: #166534;
        border: 1px solid #86efac;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .mc-unavail-pill-banner {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        padding: 0.48rem 0.8rem;
        border-radius: 10px;
        background: #e5e7eb;
        color: #6b7280;
        border: 1px solid #d1d5db;
        font-size: 0.84rem;
        font-weight: 700;
        cursor: not-allowed;
        pointer-events: none;
        user-select: none;
    }

    .mc-thumb-wrap {
        width: 136px;
        height: 94px;
        border-radius: 10px;
        overflow: hidden;
        flex-shrink: 0;
        border: 1px solid var(--card-border);
        background: #f3ede4;
        position: relative;
    }

    .mc-thumb-wrap img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
    }

    .mc-thumb-placeholder {
        width: 100%;
        height: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        gap: 4px;
        color: #78716c;
        font-size: 0.72rem;
        font-weight: 600;
        background: linear-gradient(135deg, #f5efe6 0%, #e7ddd0 100%);
    }

    .mc-body {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }

    .mc-top-row {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 0.75rem;
    }

    .mc-title-group {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 0.45rem;
        min-width: 0;
    }

    .mc-diet-icon {
        display: inline-flex;
        align-items: center;
        flex-shrink: 0;
    }

    .mc-dish-name {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.08rem;
        font-weight: 700;
        color: var(--text-main);
        margin: 0;
        line-height: 1.3;
    }

    .mc-unavail-badge {
        font-size: 0.7rem;
        font-weight: 700;
        padding: 1px 7px;
        border-radius: 999px;
        background: #1f2937;
        color: #fef3c7;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    /* Special Menu Highlight Badges (Best Seller, Must Try, Chef's Special) */
    .mc-hl-badge {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.7rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        white-space: nowrap;
        line-height: 1.3;
    }

    .mc-hl-bestseller {
        background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%);
        color: #92400e;
        border: 1px solid #f59e0b;
    }

    .mc-hl-musttry {
        background: linear-gradient(135deg, #ffe4e6 0%, #fecdd3 100%);
        color: #9f1239;
        border: 1px solid #fb7185;
    }

    .mc-hl-chefspecial {
        background: linear-gradient(135deg, #f3e8ff 0%, #e9d5ff 100%);
        color: #6b21a8;
        border: 1px solid #c084fc;
    }

    /* Right side of each Menu Card Row: Cuisine Type + Price */
    .mc-right-col {
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        gap: 0.35rem;
        flex-shrink: 0;
        text-align: right;
    }

    .mc-cuisine-badge {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: var(--cuisine-fg);
        background: var(--cuisine-bg);
        border: 1px solid var(--cuisine-border);
        white-space: nowrap;
    }

    .mc-price {
        font-size: 1.04rem;
        font-weight: 800;
        color: var(--brand-accent);
        background: #fff7ed;
        border: 1px solid #fed7aa;
        padding: 2px 9px;
        border-radius: 8px;
        white-space: nowrap;
    }

    .mc-desc {
        font-size: 0.87rem;
        color: var(--text-muted);
        line-height: 1.45;
        margin: 0.35rem 0 0.45rem 0;
    }

    .mc-tags {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 5px;
    }

    .mc-chip {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 0.73rem;
        font-weight: 600;
        background: #f3f0ea;
        color: #44403c;
        border: 1px solid #e7e0d6;
    }

    .mc-chip-spice {
        background: #fef2f2;
        color: #991b1b;
        border-color: #fecaca;
    }

    .mc-chip-serving {
        background: #f8fafc;
        color: #475569;
        border-color: #e2e8f0;
    }

    /* Edit preview photo box */
    .edit-photo-preview {
        width: 100%;
        aspect-ratio: 16 / 10;
        border-radius: 10px;
        overflow: hidden;
        border: 1px solid var(--card-border);
        background: #f3ede4;
        margin-bottom: 0.5rem;
    }

    .edit-photo-preview img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
    }

    /* Admin Hero Variant */
    .menu-hero-admin {
        background: linear-gradient(135deg, #111827 0%, #3b1d14 60%, #9a3412 100%);
    }

    .role-badge {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        background: rgba(255, 237, 213, 0.16);
        border: 1px solid rgba(255, 237, 213, 0.35);
        color: #ffedd5;
        margin-bottom: 0.25rem;
    }

    /* Guest Qty Stepper & Cart Styling */
    .qty-readout {
        height: 2.45rem;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 800;
        font-size: 0.96rem;
        color: var(--brand-accent);
        background: #fff7ed;
        border: 1px solid #fed7aa;
        border-radius: 10px;
    }

    .cart-summary-banner {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        padding: 0.85rem 1.1rem;
        background: linear-gradient(90deg, #fff7ed 0%, #fffdf9 100%);
        border: 1px solid #fdba74;
        border-radius: 12px;
        margin-bottom: 0.9rem;
    }

    .cart-summary-left {
        display: inline-flex;
        align-items: center;
        gap: 0.55rem;
        font-weight: 700;
        color: var(--brand-deep);
        font-size: 0.96rem;
    }

    .cart-summary-total {
        font-size: 1.05rem;
        font-weight: 800;
        color: var(--brand-accent);
    }

    .cart-line-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        padding: 0.3rem 0;
    }

    .cart-line-left {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        min-width: 0;
        flex: 1;
    }

    .cart-thumb-wrap {
        width: 76px;
        height: 56px;
        border-radius: 9px;
        overflow: hidden;
        flex-shrink: 0;
        border: 1px solid var(--card-border);
        background: #f3ede4;
    }

    .cart-thumb-wrap img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
    }

    .cart-line-title {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        font-weight: 700;
        color: var(--text-main);
        font-size: 0.98rem;
    }

    .cart-line-meta {
        font-size: 0.8rem;
        color: var(--text-muted);
        margin-top: 0.15rem;
    }

    .cart-line-amount {
        font-weight: 800;
        color: var(--brand-accent);
        font-size: 1rem;
        white-space: nowrap;
    }

    /* Order Receipt & Status Badges */
    .order-card-header {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.5rem;
        padding-bottom: 0.55rem;
        border-bottom: 1px dashed var(--card-border-strong);
        margin-bottom: 0.6rem;
    }

    .order-id-label {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.08rem;
        font-weight: 700;
        color: var(--brand-deep);
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
    }

    .order-status-pill {
        display: inline-block;
        padding: 3px 11px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }

    .status-pending {
        background: #fef3c7;
        color: #92400e;
        border: 1px solid #fcd34d;
    }

    .status-preparing {
        background: #e0f2fe;
        color: #075985;
        border: 1px solid #7dd3fc;
    }

    .status-ready {
        background: #dcfce7;
        color: #166534;
        border: 1px solid #86efac;
    }

    .status-served {
        background: #ede9fe;
        color: #5b21b6;
        border: 1px solid #c4b5fd;
    }

    .status-completed {
        background: #f3f4f6;
        color: #374151;
        border: 1px solid #d1d5db;
    }

    .status-cancelled {
        background: #fee2e2;
        color: #991b1b;
        border: 1px solid #fca5a5;
    }

    .order-closed-note {
        margin-top: 0.45rem;
        padding: 0.45rem 0.72rem;
        border-radius: 9px;
        background: #f5f5f4;
        border: 1px dashed #d6d3d1;
        color: #57534e;
        font-size: 0.82rem;
        font-weight: 600;
    }

    /* Guest Self-Service GST Bill, QR Payment & Official Paid Receipt */
    .pay-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.73rem;
        font-weight: 800;
        letter-spacing: 0.05em;
        text-transform: uppercase;
    }

    .pay-unpaid {
        background: #fef3c7;
        color: #92400e;
        border: 1px solid #fcd34d;
    }

    .pay-pending-qr {
        background: #e0f2fe;
        color: #075985;
        border: 1px solid #7dd3fc;
    }

    .pay-paid {
        background: #dcfce7;
        color: #166534;
        border: 1px solid #86efac;
    }

    .bill-sheet {
        background: #fffdf9;
        border: 1.5px solid #d4bfa4;
        border-radius: 14px;
        padding: 1.05rem 1.2rem;
        margin: 0.6rem 0;
        box-shadow: 0 6px 18px rgba(41, 23, 17, 0.07);
    }

    .bill-sheet-paid {
        border-color: #86efac;
        background: linear-gradient(180deg, #f0fdf4 0%, #fffdf9 28%);
    }

    .bill-brand-head {
        text-align: center;
        border-bottom: 1.5px double #d4bfa4;
        padding-bottom: 0.6rem;
        margin-bottom: 0.65rem;
    }

    .bill-brand-title {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.18rem;
        font-weight: 700;
        color: #291711;
        margin: 0;
    }

    .bill-brand-sub {
        font-size: 0.78rem;
        color: #57534e;
        margin-top: 0.16rem;
    }

    .bill-meta-grid {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: 0.4rem 1rem;
        font-size: 0.82rem;
        color: #44403c;
        margin-bottom: 0.55rem;
    }

    .bill-summary-box {
        border-top: 1px dashed #d4bfa4;
        margin-top: 0.5rem;
        padding-top: 0.55rem;
        display: flex;
        flex-direction: column;
        gap: 0.28rem;
        font-size: 0.88rem;
    }

    .bill-summary-line {
        display: flex;
        justify-content: space-between;
        color: #44403c;
    }

    .bill-summary-grand {
        display: flex;
        justify-content: space-between;
        font-size: 1.05rem;
        font-weight: 800;
        color: #9a3412;
        border-top: 1.5px solid #d4bfa4;
        margin-top: 0.25rem;
        padding-top: 0.42rem;
    }

    .qr-pay-box {
        background: linear-gradient(180deg, #fffbeb 0%, #fffdf9 100%);
        border: 1.5px solid #f59e0b;
        border-radius: 14px;
        padding: 1.1rem;
        margin: 0.65rem 0;
        text-align: center;
    }

    .qr-pay-title {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.08rem;
        font-weight: 700;
        color: #7c2d12;
        margin: 0 0 0.25rem 0;
    }

    .qr-pay-img {
        width: 210px;
        max-width: 72vw;
        height: auto;
        border-radius: 12px;
        border: 2px solid #e4d8c8;
        padding: 6px;
        background: #ffffff;
        box-shadow: 0 8px 20px rgba(41, 23, 17, 0.12);
        margin: 0.55rem auto;
        display: block;
    }

    .qr-pay-amount {
        font-size: 1.15rem;
        font-weight: 800;
        color: #9a3412;
        margin: 0.2rem 0;
    }

    .qr-pay-meta {
        font-size: 0.8rem;
        color: #57534e;
    }

    .paid-thanks-banner {
        background: linear-gradient(135deg, #14532d 0%, #15803d 100%);
        color: #ffffff;
        border-radius: 12px;
        padding: 0.85rem 1.1rem;
        margin: 0.55rem 0 0.7rem 0;
        text-align: center;
        box-shadow: 0 8px 20px rgba(21, 128, 61, 0.22);
    }

    .paid-thanks-title {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.08rem;
        font-weight: 700;
        margin: 0;
        color: #ffffff;
    }

    .paid-thanks-sub {
        font-size: 0.82rem;
        color: #dcfce7;
        margin: 0.2rem 0 0 0;
    }

    .paid-stamp {
        display: inline-block;
        padding: 0.18rem 0.75rem;
        border: 2px solid #15803d;
        border-radius: 8px;
        color: #15803d;
        font-size: 0.82rem;
        font-weight: 900;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        background: #dcfce7;
    }

    .order-meta-line {
        font-size: 0.85rem;
        color: var(--text-muted);
        margin-bottom: 0.5rem;
    }

    .order-items-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.88rem;
        margin: 0.35rem 0 0.55rem 0;
    }

    .order-items-table th {
        text-align: left;
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #78716c;
        border-bottom: 1px solid var(--card-border);
        padding: 0.35rem 0.25rem;
    }

    .order-items-table td {
        padding: 0.42rem 0.25rem;
        border-bottom: 1px solid #f2ece3;
        color: var(--text-main);
    }

    .order-items-table .num-col {
        text-align: right;
        white-space: nowrap;
    }

    .order-total-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding-top: 0.5rem;
        font-weight: 800;
        font-size: 1rem;
        color: var(--brand-deep);
    }

    /* Per-item order line row */
    .order-item-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.65rem;
        padding: 0.42rem 0.6rem;
        border: 1px solid #efe7dc;
        border-radius: 10px;
        background: #fcfaf7;
    }

    .order-item-cancelled {
        opacity: 0.55;
        text-decoration: line-through;
        background: #f5f5f4;
    }

    .order-item-left {
        min-width: 0;
        flex: 1;
    }

    .order-item-name {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-weight: 700;
        font-size: 0.94rem;
        color: var(--text-main);
    }

    .order-item-sub {
        font-size: 0.78rem;
        color: var(--text-muted);
        margin-top: 2px;
    }

    .order-item-right {
        display: flex;
        align-items: center;
        gap: 0.55rem;
        flex-shrink: 0;
    }

    .item-status-pill {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        white-space: nowrap;
    }

    .append-order-banner {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.6rem;
        padding: 0.75rem 1rem;
        border-radius: 12px;
        background: linear-gradient(90deg, #eff6ff 0%, #ffffff 100%);
        border: 1px solid #93c5fd;
        color: #1e3a8a;
        font-weight: 600;
        font-size: 0.9rem;
        margin-bottom: 0.8rem;
    }

    /* Section Headings with inline SVG */
    .section-heading {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.3rem;
        font-weight: 700;
        color: var(--brand-deep);
        margin: 0.25rem 0 0.8rem 0;
    }

    /* Bordered Streamlit containers styled as crisp floating cards over the 50% food backdrop */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: rgba(255, 253, 249, 0.94);
        border-radius: 14px !important;
        border-color: var(--card-border-strong) !important;
        box-shadow: 0 5px 18px rgba(41, 23, 17, 0.11);
    }

    /* Outer Menu Card sheet stays gently translucent so the 50% food photo shows behind item cards */
    div[data-testid="stVerticalBlockBorderWrapper"]:has(.menu-card-banner),
    .st-key-menu_card_sheet,
    .st-key-menu_card_sheet > div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: rgba(255, 250, 244, 0.30) !important;
        border-color: rgba(180, 83, 9, 0.32) !important;
        box-shadow: 0 12px 32px rgba(41, 23, 17, 0.16);
    }

    /* Individual dish item cards sit crisply on top of the 50% food background (zero GPU blur lag) */
    [class*="st-key-mc_dish_card_"],
    div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stVerticalBlockBorderWrapper"],
    div[data-testid="stVerticalBlockBorderWrapper"]:has(.mc-item) {
        background-color: rgba(255, 253, 249, 0.95) !important;
        border-color: var(--card-border-strong) !important;
        border-radius: 14px !important;
        box-shadow: 0 5px 16px rgba(41, 23, 17, 0.13);
    }

    /* Keep filter controls, search bar & secondary buttons crisp over the 50% food backdrop */
    [data-testid="stExpander"] {
        background-color: rgba(255, 253, 249, 0.94) !important;
        border-radius: 12px !important;
        border: 1px solid var(--card-border-strong) !important;
        box-shadow: 0 4px 14px rgba(41, 23, 17, 0.09);
    }

    [data-testid="stTextInput"] > div > div,
    [data-testid="stSegmentedControl"] {
        background-color: rgba(255, 253, 249, 0.94) !important;
        border-radius: 10px;
    }

    [data-testid="stPills"] button {
        background-color: rgba(255, 253, 249, 0.94) !important;
        border: 1px solid var(--card-border-strong) !important;
        font-weight: 700 !important;
        color: var(--brand-deep) !important;
    }

    [data-testid="stPills"] button[aria-pressed="true"],
    [data-testid="stPills"] button[kind="pillsActive"] {
        background-color: #9a3412 !important;
        border-color: #7c2d12 !important;
        color: #ffffff !important;
    }

    /* Touch-friendly buttons */
    .stButton > button {
        border-radius: 10px;
        font-weight: 600;
        min-height: 2.45rem;
    }

    .stButton > button[kind="secondary"] {
        background-color: rgba(255, 253, 249, 0.94) !important;
        border-color: var(--card-border-strong) !important;
    }

    /* Tablet adjustments */
    @media (max-width: 1024px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }
        .menu-hero-title {
            font-size: 1.5rem;
        }
    }

    /* Phone adjustments */
    @media (max-width: 768px) {
        .block-container {
            padding-top: 0.85rem;
            padding-left: 0.7rem;
            padding-right: 0.7rem;
        }
        .menu-hero {
            padding: 1rem 1.05rem;
            border-radius: 12px;
        }
        .menu-hero-title {
            font-size: 1.3rem;
        }
        .menu-hero-sub {
            font-size: 0.82rem;
        }
        .menu-card-title {
            font-size: 1.38rem;
        }
        .mc-category-name {
            font-size: 1.05rem;
        }
        .mc-category-right-hint {
            display: none;
        }
        .mc-item {
            flex-direction: column;
            gap: 0.65rem;
        }
        .mc-thumb-wrap {
            width: 100%;
            height: 158px;
        }
        .mc-top-row {
            gap: 0.5rem;
        }
        .mc-dish-name {
            font-size: 1rem;
        }
        .mc-cuisine-badge {
            font-size: 0.71rem;
            padding: 2px 8px;
        }
        .stButton > button {
            min-height: 2.7rem;
            font-size: 0.9rem;
        }
        .tch-splash-collage {
            grid-template-columns: repeat(3, 1fr);
            grid-template-rows: repeat(4, 1fr);
            gap: 4px;
            padding: 4px;
        }
        .tch-splash-center {
            padding: 1.55rem 1.45rem;
            border-radius: 18px;
        }
        .tch-splash-subtitle {
            font-size: 0.82rem;
        }
    }
</style>
"""
