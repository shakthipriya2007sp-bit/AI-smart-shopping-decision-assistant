/**
 * SmartCart AI — Rendering & state orchestration module.
 * Safety rule (NFR-10): never injects untrusted text via innerHTML.
 * All dynamic text uses textContent and document.createElement.
 */
(function () {
  'use strict';

  var STORAGE_KEY = 'smartcart_state_v1';
  var BASE_WEIGHTS = { affordability: 30, rating: 25, features: 25, preference: 20 };

  var configNode = document.getElementById('smartcart-config');
  var APP_CONFIG = { categoryFeatures: {}, sampleNotice: 'Sample data, not live prices.' };
  if (configNode) {
    try {
      APP_CONFIG = JSON.parse(configNode.textContent || '{}');
    } catch (_e) {}
  }

  var CATEGORY_LABELS = Object.assign(
    {
      phones: 'Smartphones (Phones)',
      laptops: 'Laptops',
      headphones: 'Headphones',
      electronics: 'Electronics',
      home_appliances: 'Home Appliances',
      fashion: 'Fashion',
      accessories: 'Accessories'
    },
    APP_CONFIG.categoryLabels || {}
  );

  function defaultState() {
    return {
      category: 'all',
      search: '',
      budget: 30000,
      preferences: [],
      weights: { affordability: 3, rating: 3, features: 3, preference: 3 },
      compareIds: []
    };
  }

  function loadState() {
    var s = defaultState();
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object') {
          if (parsed.category === 'all' || (parsed.category && CATEGORY_LABELS[parsed.category])) {
            s.category = parsed.category;
          }
          if (typeof parsed.search === 'string') s.search = parsed.search;
          if (parsed.budget === null) s.budget = null;
          else if (typeof parsed.budget === 'number' && isFinite(parsed.budget) && parsed.budget > 0) {
            s.budget = parsed.budget;
          }
          if (Array.isArray(parsed.preferences)) {
            s.preferences = parsed.preferences.filter(function (f) { return typeof f === 'string'; });
          }
          if (parsed.weights && typeof parsed.weights === 'object') {
            ['affordability', 'rating', 'features', 'preference'].forEach(function (k) {
              var v = parseInt(parsed.weights[k], 10);
              if (!isNaN(v) && v >= 1 && v <= 5) s.weights[k] = v;
            });
          }
          if (Array.isArray(parsed.compareIds)) {
            s.compareIds = parsed.compareIds
              .map(function (id) { return parseInt(id, 10); })
              .filter(function (id) { return !isNaN(id) && id > 0; })
              .slice(0, 4);
          }
        }
      }
    } catch (_e) {}
    return s;
  }

  var state = loadState();
  var productCacheById = {};
  var currentCategoryPool = [];
  var wishlistIdSet = new Set();

  function safeHttpUrl(url) {
    if (!url || typeof url !== 'string') return '';
    var trimmed = url.trim();
    if (!trimmed) return '';
    try {
      var parsed = new URL(trimmed);
      if (parsed.protocol === 'http:' || parsed.protocol === 'https:') return parsed.href;
    } catch (_e) {}
    return '';
  }

  function showToast(message, type) {
    var container = document.getElementById('toast-container');
    if (!container) return;
    var kind = type || 'info';
    var cls = 'sc-toast flex items-start gap-2 p-gutter-sm px-gutter-md rounded-md border shadow-md font-body text-body-md ';
    var iconName = 'info';
    if (kind === 'success') {
      cls += 'bg-success-container border-success text-on-success-container';
      iconName = 'check_circle';
    } else if (kind === 'error') {
      cls += 'bg-light-error-container border-light-error text-light-on-error-container';
      iconName = 'error';
    } else {
      cls += 'bg-light-surface-container-lowest border-light-primary text-light-on-surface';
      iconName = 'info';
    }
    var toast = el('div', cls);
    toast.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    toast.appendChild(makeIcon(iconName, 'text-[18px] shrink-0 mt-0.5'));
    toast.appendChild(el('span', 'flex-1', message));
    var closeBtn = el('button', 'text-current opacity-70 hover:opacity-100 leading-none px-1', '×');
    closeBtn.type = 'button';
    closeBtn.setAttribute('aria-label', 'Dismiss notification');
    closeBtn.addEventListener('click', function () { toast.remove(); });
    toast.appendChild(closeBtn);
    container.appendChild(toast);
    setTimeout(function () { if (toast.parentNode) toast.remove(); }, 3500);
  }

  function updateNavWishlistBadge(count) {
    var badge = document.getElementById('nav-wishlist-count');
    if (!badge) return;
    var n = typeof count === 'number' ? count : wishlistIdSet.size;
    badge.textContent = String(n);
    if (n > 0) badge.classList.remove('hidden');
    else badge.classList.add('hidden');
  }

  async function syncWishlistIds() {
    try {
      var data = await window.SmartCartAPI.getWishlist();
      wishlistIdSet = new Set(data.ids || []);
      updateNavWishlistBadge(data.count);
    } catch (_e) {}
  }

  async function toggleWishlist(product) {
    var pid = typeof product === 'object' ? product.id : product;
    var name = typeof product === 'object' ? product.name : 'Product';
    try {
      if (wishlistIdSet.has(pid)) {
        var rmRes = await window.SmartCartAPI.removeFromWishlist(pid);
        wishlistIdSet = new Set(rmRes.ids || []);
        updateNavWishlistBadge(rmRes.wishlist_count);
        showToast('Removed ' + name + ' from wishlist.', 'info');
        return false;
      } else {
        var addRes = await window.SmartCartAPI.addToWishlist(pid);
        wishlistIdSet = new Set(addRes.ids || []);
        updateNavWishlistBadge(addRes.wishlist_count);
        showToast('Saved ' + name + ' to wishlist.', 'success');
        return true;
      }
    } catch (err) {
      showToast(err.message, 'error');
      return wishlistIdSet.has(pid);
    }
  }

  function makeOriginPill(isSample) {
    return isSample
      ? el('span', 'inline-flex items-center px-2 py-0.5 rounded-full bg-light-surface-container border border-light-outline-variant text-light-on-surface-variant font-label text-label-sm', 'Sample')
      : el('span', 'inline-flex items-center px-2 py-0.5 rounded-full bg-light-primary/10 border border-light-primary/30 text-light-primary font-label text-label-sm', 'Custom');
  }

  function makeSafeProductImg(url, altText, className) {
    var safe = safeHttpUrl(url);
    if (!safe) return null;
    var img = document.createElement('img');
    img.src = safe;
    img.alt = String(altText || 'Product image');
    img.className = className || 'sc-product-thumb';
    img.loading = 'lazy';
    img.referrerPolicy = 'no-referrer';
    img.addEventListener('error', function () { img.hidden = true; });
    return img;
  }

  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_e) {}
  }

  function formatINR(num) {
    var n = Math.round(Number(num) || 0);
    return '₹' + n.toLocaleString('en-IN');
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var SVG_ICONS = {
    info: [{ tag: 'circle', cx: '12', cy: '12', r: '9' }, { tag: 'path', d: 'M12 16v-4M12 8h.01' }],
    check_circle: [{ tag: 'circle', cx: '12', cy: '12', r: '9' }, { tag: 'path', d: 'M9 12l2 2 4-4' }],
    error: [{ tag: 'circle', cx: '12', cy: '12', r: '9' }, { tag: 'path', d: 'M12 8v4M12 16h.01' }],
    favorite: [{ tag: 'path', fill: 'currentColor', stroke: 'none', d: 'M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z' }],
    favorite_border: [{ tag: 'path', d: 'M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z' }],
    open_in_new: [{ tag: 'path', d: 'M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6M15 3h6v6M10 14L21 3' }],
    close: [{ tag: 'path', d: 'M18 6L6 18M6 6l12 12' }],
    payments: [{ tag: 'rect', x: '2', y: '6', width: '20', height: '12', rx: '2' }, { tag: 'circle', cx: '12', cy: '12', r: '2.5' }],
    verified: [{ tag: 'path', d: 'M12 2l2.4 2.4 3.4-.5.5 3.4L21 9.6l-1.5 3.1L21 15.8l-2.7 2.3-.5 3.4-3.4-.5L12 23l-2.4-2-3.4.5-.5-3.4L3 15.8l1.5-3.1L3 9.6l2.7-2.3.5-3.4 3.4.5L12 2z' }, { tag: 'path', d: 'M9 12l2 2 4-4' }],
    arrow_forward: [{ tag: 'path', d: 'M5 12h14M13 6l6 6-6 6' }],
    inventory_2: [{ tag: 'rect', x: '3', y: '4', width: '18', height: '4', rx: '1' }, { tag: 'path', d: 'M5 8v11a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8M10 12h4' }],
    history: [{ tag: 'path', d: 'M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2' }]
  };

  function makeIcon(name, className) {
    var cls = className || '';
    var sizeMatch = cls.match(/text-\[(\d+)px\]/);
    var px = sizeMatch ? sizeMatch[1] : '18';
    var svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('class', 'sc-icon ' + cls);
    svg.setAttribute('width', px);
    svg.setAttribute('height', px);
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '2');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    var shapes = SVG_ICONS[name] || SVG_ICONS.info;
    shapes.forEach(function (spec) {
      var shape = document.createElementNS(SVG_NS, spec.tag);
      Object.keys(spec).forEach(function (attr) {
        if (attr !== 'tag') shape.setAttribute(attr, spec[attr]);
      });
      svg.appendChild(shape);
    });
    return svg;
  }

  function makeBadge(badgeKey) {
    if (!badgeKey) return null;
    if (badgeKey === 'best_choice') {
      return el('span', 'inline-flex items-center gap-1 px-gutter-sm py-0.5 rounded-full bg-success-container text-on-success-container font-label text-label-sm', 'Best choice');
    }
    if (badgeKey === 'best_value') {
      return el('span', 'inline-flex items-center gap-1 px-gutter-sm py-0.5 rounded-full bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm', 'Best value');
    }
    if (badgeKey === 'lowest_price') {
      return el('span', 'inline-flex items-center gap-1 px-gutter-sm py-0.5 rounded-full bg-warning-container text-on-warning-container font-label text-label-sm', 'Lowest price');
    }
    return null;
  }

  function makeEmptyCard(titleText, bodyText, actionLabel, actionHref) {
    var box = el('div', 'col-span-full p-gutter-xl rounded-lg bg-light-surface-container-low border border-light-outline-variant text-center flex flex-col items-center gap-gutter-sm');
    box.appendChild(el('p', 'font-title text-title-md text-light-on-surface', titleText));
    box.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant max-w-lg', bodyText));
    if (actionLabel && actionHref) {
      var a = el('a', 'mt-2 inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs min-h-[40px] rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container transition-colors duration-state-change', actionLabel);
      a.href = actionHref;
      box.appendChild(a);
    }
    return box;
  }

  function makeErrorCard(message) {
    var box = el('div', 'col-span-full p-gutter-lg rounded-lg bg-light-error-container/60 border border-light-error text-light-on-error-container flex items-start gap-gutter-sm');
    box.setAttribute('role', 'alert');
    box.appendChild(makeIcon('error', 'text-[20px] shrink-0 mt-0.5'));
    var textWrap = el('div', 'flex flex-col gap-1');
    textWrap.appendChild(el('p', 'font-title text-title-md', 'Could not load data'));
    textWrap.appendChild(el('p', 'font-body text-body-md', message));
    box.appendChild(textWrap);
    return box;
  }

  // Exact SRS §5 preview scoring for live Home card indicators (authoritative scoring runs on backend).
  function computePreviewScores(products, pool) {
    var maxFeat = pool.reduce(function (m, p) { return Math.max(m, (p.features || []).length); }, 0);
    var hasBudget = state.budget !== null && state.budget > 0;
    var hasPrefs = state.preferences.length > 0;

    function rawMetrics(prod) {
      var overBudget = hasBudget && prod.price > state.budget;
      var aff = hasBudget ? (overBudget ? 0 : Math.max(0, 100 * (1 - 0.5 * prod.price / state.budget))) : null;
      var rat = (prod.rating / 5) * 100;
      var feat = maxFeat > 0 ? ((prod.features || []).length / maxFeat) * 100 : 0;
      var fLower = (prod.features || []).map(function (f) { return f.toLowerCase(); });
      var matched = hasPrefs
        ? state.preferences.filter(function (pf) { return fLower.indexOf(pf.toLowerCase()) !== -1; }).length
        : 0;
      var pref = hasPrefs ? (matched / state.preferences.length) * 100 : null;

      var wAff = aff !== null ? BASE_WEIGHTS.affordability * (state.weights.affordability / 3) : 0;
      var wRat = BASE_WEIGHTS.rating * (state.weights.rating / 3);
      var wFeat = BASE_WEIGHTS.features * (state.weights.features / 3);
      var wPref = pref !== null ? BASE_WEIGHTS.preference * (state.weights.preference / 3) : 0;
      var wSum = wAff + wRat + wFeat + wPref;
      var score = wSum > 0 ? ((aff || 0) * wAff + rat * wRat + feat * wFeat + (pref || 0) * wPref) / wSum : 0;
      var rawVal = prod.price > 0 ? ((rat + feat) / 2) / prod.price : 0;
      return { score: Math.round(score * 10) / 10, overBudget: overBudget, rawVal: rawVal };
    }

    var maxRawVal = pool.reduce(function (m, p) { return Math.max(m, rawMetrics(p).rawVal); }, 0);
    var scored = products.map(function (p) {
      var m = rawMetrics(p);
      return Object.assign({}, p, {
        score: m.score,
        over_budget: m.overBudget,
        value_score: maxRawVal > 0 ? Math.round((m.rawVal / maxRawVal) * 1000) / 10 : 0,
        badge: null
      });
    });

    var eligible = scored.filter(function (p) { return !p.over_budget; })
      .sort(function (a, b) { return b.score - a.score || a.price - b.price || a.id - b.id; });
    var bestChoiceId = eligible.length ? eligible[0].id : null;
    var bestValSorted = scored.slice().sort(function (a, b) { return b.value_score - a.value_score || a.price - b.price || a.id - b.id; });
    var bestValId = bestValSorted.length ? bestValSorted[0].id : null;
    var lowestSorted = scored.slice().sort(function (a, b) { return a.price - b.price || b.score - a.score || a.id - b.id; });
    var lowestId = lowestSorted.length ? lowestSorted[0].id : null;

    scored.forEach(function (p) {
      if (p.id === bestChoiceId) p.badge = 'best_choice';
      else if (p.id === bestValId) p.badge = 'best_value';
      else if (p.id === lowestId) p.badge = 'lowest_price';
    });
    return scored;
  }

  function formatTimestamp(iso) {
    if (!iso) return '';
    try {
      var d = new Date(iso);
      return d.toLocaleString('en-IN', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch (_e) {
      return iso;
    }
  }

  // ---------- Product Details Modal (FR-05) ----------
  var modal = document.getElementById('product-modal');
  var modalClose = document.getElementById('product-modal-close');
  var modalTitle = document.getElementById('product-modal-title');
  var modalBrand = document.getElementById('product-modal-brand');
  var modalMeta = document.getElementById('product-modal-meta');
  var modalBody = document.getElementById('product-modal-body');

  function closeProductModal() {
    if (modal) modal.hidden = true;
  }

  if (modal && modalClose) {
    modalClose.addEventListener('click', closeProductModal);
    modal.addEventListener('click', function (e) {
      if (e.target === modal) closeProductModal();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !modal.hidden) closeProductModal();
    });
  }

  async function openProductModal(productId) {
    if (!modal || !modalBody) return;
    modalTitle.textContent = 'Loading product...';
    modalBrand.textContent = '';
    modalMeta.textContent = '';
    modalBody.textContent = '';
    var modalOrigin = document.getElementById('product-modal-origin');
    var modalNoticeText = document.getElementById('product-modal-notice-text');
    if (modalOrigin) modalOrigin.textContent = '';
    modal.hidden = false;

    try {
      var data = await window.SmartCartAPI.getProduct(productId);
      var p = data.product;
      productCacheById[p.id] = p;
      modalBrand.textContent = p.brand + ' · ' + (CATEGORY_LABELS[p.category] || p.category);
      if (modalOrigin) {
        modalOrigin.textContent = p.is_sample ? 'Sample' : 'Custom';
        modalOrigin.className = p.is_sample
          ? 'px-2 py-0.5 rounded-full bg-light-surface-container border border-light-outline-variant text-light-on-surface-variant font-label text-label-sm'
          : 'px-2 py-0.5 rounded-full bg-light-primary/10 border border-light-primary/30 text-light-primary font-label text-label-sm';
      }
      if (modalNoticeText) {
        modalNoticeText.textContent = p.is_sample ? 'Sample data, not live prices' : 'Manually added custom product';
      }
      modalTitle.textContent = p.name;
      modalMeta.textContent = formatINR(p.price) + ' · ★ ' + Number(p.rating).toFixed(1) + ' / 5';

      var safeImg = makeSafeProductImg(p.image_url, p.name, 'w-full max-h-56 object-cover rounded-md border border-light-outline-variant bg-light-surface-container-low');
      if (safeImg) modalBody.appendChild(safeImg);

      if (p.description) {
        modalBody.appendChild(el('p', 'font-body text-body-md text-light-on-surface', p.description));
      }

      // Action bar: Wishlist + safe external link
      var actionRow = el('div', 'flex flex-wrap items-center gap-gutter-sm');
      var wBtn = el('button', 'inline-flex items-center gap-1 px-gutter-md py-1.5 min-h-[38px] rounded-md border border-light-outline-variant font-label text-label-sm text-light-on-surface hover:border-light-primary', '');
      wBtn.type = 'button';
      function syncModalWishLabel() {
        wBtn.textContent = '';
        var saved = wishlistIdSet.has(p.id);
        wBtn.appendChild(makeIcon(saved ? 'favorite' : 'favorite_border', saved ? 'text-[16px] text-light-error' : 'text-[16px]'));
        wBtn.appendChild(el('span', '', saved ? 'In wishlist' : 'Save to wishlist'));
      }
      syncModalWishLabel();
      wBtn.addEventListener('click', async function () {
        await toggleWishlist(p);
        syncModalWishLabel();
      });
      actionRow.appendChild(wBtn);

      var safeLink = safeHttpUrl(p.product_link);
      if (safeLink) {
        var ext = el('a', 'inline-flex items-center gap-1 px-gutter-md py-1.5 min-h-[38px] rounded-md bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm hover:bg-light-surface-container-high', '');
        ext.href = safeLink;
        ext.target = '_blank';
        ext.rel = 'noopener noreferrer';
        ext.appendChild(makeIcon('open_in_new', 'text-[16px]'));
        ext.appendChild(el('span', '', 'Open product link'));
        actionRow.appendChild(ext);
      }
      modalBody.appendChild(actionRow);

      // Features
      if ((p.features || []).length > 0) {
        var featSec = el('div', 'flex flex-col gap-gutter-xs');
        featSec.appendChild(el('h3', 'font-title text-title-md text-light-on-surface', 'Features'));
        var featWrap = el('div', 'flex flex-wrap gap-gutter-xs');
        (p.features || []).forEach(function (f) {
          featWrap.appendChild(el('span', 'px-gutter-sm py-1 rounded-full bg-light-surface-container-low border border-light-outline-variant font-label text-label-sm text-light-on-surface', f));
        });
        featSec.appendChild(featWrap);
        modalBody.appendChild(featSec);
      }

      // Specs
      if (Object.keys(p.specs || {}).length > 0) {
        var specsSec = el('div', 'flex flex-col gap-gutter-xs');
        specsSec.appendChild(el('h3', 'font-title text-title-md text-light-on-surface', 'Specifications'));
        var specsList = el('dl', 'grid grid-cols-1 sm:grid-cols-2 gap-gutter-xs p-gutter-md rounded-md bg-light-surface-container-low border border-light-outline-variant');
        Object.keys(p.specs || {}).forEach(function (key) {
          var row = el('div', 'flex flex-col');
          row.appendChild(el('dt', 'font-label text-label-sm text-light-on-surface-variant', key));
          row.appendChild(el('dd', 'font-body text-body-md text-light-on-surface', p.specs[key]));
          specsList.appendChild(row);
        });
        specsSec.appendChild(specsList);
        modalBody.appendChild(specsSec);
      }

      // Pros & Cons
      if ((p.pros || []).length > 0 || (p.cons || []).length > 0) {
        var pcGrid = el('div', 'grid grid-cols-1 sm:grid-cols-2 gap-gutter-md');
        var prosBox = el('div', 'p-gutter-md rounded-md bg-success-container/40 border border-success/40 flex flex-col gap-1');
        prosBox.appendChild(el('h3', 'font-label text-label-md text-on-success-container', 'Pros'));
        (p.pros || []).forEach(function (item) {
          prosBox.appendChild(el('p', 'font-body text-body-md text-on-success-container', '+ ' + item));
        });
        var consBox = el('div', 'p-gutter-md rounded-md bg-light-surface-container border border-light-outline-variant flex flex-col gap-1');
        consBox.appendChild(el('h3', 'font-label text-label-md text-light-on-surface', 'Cons'));
        (p.cons || []).forEach(function (item) {
          consBox.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', '− ' + item));
        });
        pcGrid.appendChild(prosBox);
        pcGrid.appendChild(consBox);
        modalBody.appendChild(pcGrid);
      }
    } catch (err) {
      modalTitle.textContent = 'Product unavailable';
      modalBody.appendChild(makeErrorCard(err.message));
    }
  }

  function effectiveWeightPercentages(hasBudgetOverride, hasPrefsOverride) {
    var hasBudget = typeof hasBudgetOverride === 'boolean'
      ? hasBudgetOverride
      : (state.budget !== null && state.budget > 0);
    var hasPrefs = typeof hasPrefsOverride === 'boolean'
      ? hasPrefsOverride
      : (state.preferences.length > 0);
    var raw = {
      affordability: hasBudget ? BASE_WEIGHTS.affordability * (state.weights.affordability / 3) : null,
      rating: BASE_WEIGHTS.rating * (state.weights.rating / 3),
      features: BASE_WEIGHTS.features * (state.weights.features / 3),
      preference: hasPrefs ? BASE_WEIGHTS.preference * (state.weights.preference / 3) : null
    };
    var sum = 0;
    Object.keys(raw).forEach(function (k) { if (raw[k] !== null) sum += raw[k]; });
    var out = {};
    Object.keys(raw).forEach(function (k) {
      out[k] = raw[k] !== null && sum > 0 ? Math.round((raw[k] / sum) * 1000) / 10 : null;
    });
    return out;
  }

  // ---------- PAGE: HOME (/) ----------
  function initHomePage() {
    var searchInput = document.getElementById('search-input');
    var catSelect = document.getElementById('category-select');
    var budgetInput = document.getElementById('budget-input');
    var budgetSlider = document.getElementById('budget-slider');
    var budgetDisplay = document.getElementById('budget-display');
    var clearBudgetBtn = document.getElementById('clear-budget-btn');
    var budgetError = document.getElementById('budget-error');
    var budgetErrorText = document.getElementById('budget-error-text');
    var prefList = document.getElementById('preference-list');
    var productGrid = document.getElementById('product-grid');
    var statusEl = document.getElementById('status-message');
    var trayCount = document.getElementById('tray-count');
    var traySummary = document.getElementById('tray-summary');
    var trayChips = document.getElementById('tray-chips');
    var trayWarning = document.getElementById('tray-warning');
    var trayCompareBtn = document.getElementById('tray-compare-btn');
    var recBtn = document.getElementById('get-recommendation-btn');

    var warnTimer = null;
    function showTrayWarning(msg) {
      trayWarning.textContent = msg;
      trayWarning.hidden = false;
      clearTimeout(warnTimer);
      warnTimer = setTimeout(function () { trayWarning.hidden = true; }, 4000);
    }

    function sanitizePreferencesForCategory() {
      if (state.category === 'all') {
        state.preferences = [];
        return;
      }
      var valid = APP_CONFIG.categoryFeatures[state.category] || [];
      state.preferences = state.preferences.filter(function (f) { return valid.indexOf(f) !== -1; });
    }

    function updateBudgetUI() {
      if (state.budget === null) {
        budgetInput.value = '';
        budgetDisplay.textContent = 'No budget limit';
        budgetError.hidden = true;
        budgetInput.removeAttribute('aria-invalid');
      } else {
        budgetInput.value = String(state.budget);
        budgetSlider.value = String(Math.min(120000, Math.max(2000, state.budget)));
        budgetDisplay.textContent = formatINR(state.budget);
        budgetError.hidden = true;
        budgetInput.removeAttribute('aria-invalid');
      }
    }

    function renderPreferences() {
      prefList.textContent = '';
      if (state.category === 'all') {
        prefList.appendChild(
          el(
            'p',
            'font-body text-body-md text-light-on-surface-variant',
            'Showing all categories. Select a specific category above to filter by preferred features.'
          )
        );
        return;
      }
      var feats = APP_CONFIG.categoryFeatures[state.category] || [];
      feats.forEach(function (feat) {
        var label = el('label', 'inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-full border border-light-outline-variant bg-light-surface-container-low cursor-pointer hover:border-light-primary transition-colors duration-state-change');
        var cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.value = feat;
        cb.checked = state.preferences.indexOf(feat) !== -1;
        cb.className = 'rounded border-light-outline text-light-primary focus:ring-light-primary';
        cb.addEventListener('change', function () {
          if (cb.checked) {
            if (state.preferences.indexOf(feat) === -1) state.preferences.push(feat);
          } else {
            state.preferences = state.preferences.filter(function (f) { return f !== feat; });
          }
          saveState();
          renderProducts(currentFilteredProducts);
        });
        label.appendChild(cb);
        label.appendChild(el('span', 'font-label text-label-md text-light-on-surface', feat));
        prefList.appendChild(label);
      });
    }

    function renderTray() {
      trayChips.textContent = '';
      trayCount.textContent = String(state.compareIds.length);
      traySummary.textContent = state.compareIds.length === 0
        ? 'Select 2 to 4 products to compare'
        : state.compareIds.length + ' of 4 selected for comparison';

      state.compareIds.forEach(function (id) {
        var prod = productCacheById[id];
        var label = prod ? prod.name : 'Product #' + id;
        var chip = el('span', 'inline-flex items-center gap-gutter-xs px-gutter-sm py-1 rounded-full bg-light-surface-container text-light-on-surface font-label text-label-sm border border-light-outline-variant');
        chip.appendChild(el('span', '', label));
        var rm = el('button', 'text-light-on-surface-variant hover:text-light-error focus-visible:outline-none px-0.5', '×');
        rm.type = 'button';
        rm.setAttribute('aria-label', 'Remove ' + label + ' from comparison');
        rm.addEventListener('click', function () {
          state.compareIds = state.compareIds.filter(function (cid) { return cid !== id; });
          saveState();
          renderTray();
          renderProducts(currentFilteredProducts);
        });
        chip.appendChild(rm);
        trayChips.appendChild(chip);
      });

      if (state.compareIds.length < 2) {
        trayCompareBtn.setAttribute('aria-disabled', 'true');
        trayCompareBtn.classList.add('opacity-50', 'pointer-events-none');
      } else {
        trayCompareBtn.removeAttribute('aria-disabled');
        trayCompareBtn.classList.remove('opacity-50', 'pointer-events-none');
      }
    }

    var currentFilteredProducts = [];

    function renderProducts(products) {
      productGrid.textContent = '';
      var isAll = state.category === 'all';
      var catName = isAll ? 'all categories' : (CATEGORY_LABELS[state.category] || state.category);

      if (!products || products.length === 0) {
        statusEl.textContent = 'No products match. Try another name or clear your search.';
        productGrid.appendChild(
          makeEmptyCard(
            'No products match your search',
            'Try clearing the search box or switching categories.',
            null,
            null
          )
        );
        return;
      }

      var scored;
      var sortMode = document.getElementById('sort-select') ? document.getElementById('sort-select').value : 'default';
      if (isAll) {
        // Score each product fairly inside its own category pool.
        var byCat = {};
        (currentCategoryPool.length ? currentCategoryPool : products).forEach(function (item) {
          if (!byCat[item.category]) byCat[item.category] = [];
          byCat[item.category].push(item);
        });
        var scoreMap = {};
        Object.keys(byCat).forEach(function (catKey) {
          computePreviewScores(byCat[catKey], byCat[catKey]).forEach(function (sp) {
            scoreMap[sp.id] = sp;
          });
        });
        scored = products.map(function (p) { return scoreMap[p.id] || p; });
      } else {
        scored = computePreviewScores(products, currentCategoryPool.length ? currentCategoryPool : products);
      }
      var sampleCnt = scored.filter(function (x) { return x.is_sample; }).length;
      var customCnt = scored.length - sampleCnt;
      var originSummary = customCnt > 0
        ? ' (' + sampleCnt + ' sample, ' + customCnt + ' custom)'
        : ' sample';
      statusEl.textContent = 'Showing all ' + scored.length + originSummary + ' products in ' + catName + (sortMode !== 'default' ? ' · Sorted' : '') + ' · Sample data, not live prices';

      scored.forEach(function (p) {
        var card = el('article', 'flex flex-col justify-between gap-gutter-md p-gutter-lg rounded-lg bg-light-surface-container-lowest border border-light-outline-variant transition-colors duration-state-change hover:border-light-primary');
        card.setAttribute('data-component-id', 'card-action');
        card.setAttribute('data-component-type', 'card');
        card.setAttribute('data-component-variant', 'action');

        var top = el('div', 'flex flex-col gap-gutter-sm');

        var thumb = makeSafeProductImg(p.image_url, p.name, 'sc-product-thumb');
        if (thumb) top.appendChild(thumb);

        var header = el('header', 'flex flex-col gap-gutter-xs');
        var metaRow = el('div', 'flex items-center justify-between gap-gutter-xs min-h-[22px]');
        var brandLabel = isAll
          ? p.brand + ' · ' + (CATEGORY_LABELS[p.category] || p.category)
          : p.brand;
        metaRow.appendChild(el('span', 'font-label text-label-md text-light-on-surface-variant truncate', brandLabel));
        var badgeWrap = el('div', 'flex items-center gap-1 shrink-0');
        var badgeEl = makeBadge(p.badge);
        if (badgeEl) badgeWrap.appendChild(badgeEl);
        if (!p.is_sample) badgeWrap.appendChild(makeOriginPill(false));
        metaRow.appendChild(badgeWrap);
        header.appendChild(metaRow);

        var nameBtn = el('button', 'text-left font-headline text-title-lg text-light-on-surface hover:text-light-primary focus-visible:outline-none', p.name);
        nameBtn.type = 'button';
        nameBtn.setAttribute('aria-label', 'View details for ' + p.name);
        nameBtn.addEventListener('click', function () { openProductModal(p.id); });
        header.appendChild(nameBtn);

        if (p.description) {
          header.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant sc-clamp-2', p.description));
        }

        var priceRow = el('div', 'flex items-baseline justify-between gap-gutter-sm');
        priceRow.appendChild(el('span', 'font-headline text-headline-md text-light-on-surface tabular-nums', formatINR(p.price)));
        priceRow.appendChild(el('span', 'font-label text-label-md text-light-on-surface-variant tabular-nums', '★ ' + Number(p.rating).toFixed(1) + ' / 5'));

        var budgetBadge;
        if (state.budget === null) {
          budgetBadge = el('div', 'inline-flex items-center gap-1 px-gutter-sm py-1 rounded-md bg-light-surface-container text-light-on-surface-variant font-label text-label-sm w-fit', 'No budget limit');
        } else if (p.over_budget) {
          budgetBadge = el('div', 'inline-flex items-center gap-1 px-gutter-sm py-1 rounded-md bg-light-error-container text-light-on-error-container font-label text-label-sm w-fit', 'Over budget by ' + formatINR(p.price - state.budget));
        } else {
          budgetBadge = el('div', 'inline-flex items-center gap-1 px-gutter-sm py-1 rounded-md bg-success-container/60 text-on-success-container font-label text-label-sm w-fit', 'Within budget');
        }

        var featList = el('ul', 'flex flex-col gap-1 font-body text-body-md text-light-on-surface-variant');
        (p.features || []).slice(0, 3).forEach(function (f) {
          featList.appendChild(el('li', '', '• ' + f));
        });

        var scoreBox = el('div', 'flex flex-col gap-1 pt-gutter-xs');
        var scoreRow = el('div', 'flex justify-between font-label text-label-sm');
        scoreRow.appendChild(el('span', 'text-light-on-surface-variant', 'Decision score'));
        scoreRow.appendChild(el('span', 'text-light-primary tabular-nums', p.score.toFixed(1) + ' / 100'));
        var track = el('div', 'w-full h-2 rounded-full bg-light-surface-container-high overflow-hidden');
        var bar = el('div', 'h-full rounded-full bg-light-primary');
        bar.style.width = Math.min(100, Math.max(0, p.score)) + '%';
        track.appendChild(bar);
        scoreBox.appendChild(scoreRow);
        scoreBox.appendChild(track);

        top.appendChild(header);
        top.appendChild(priceRow);
        top.appendChild(budgetBadge);
        top.appendChild(featList);
        top.appendChild(scoreBox);

        var footer = el('footer', 'pt-gutter-sm border-t border-light-outline-variant flex items-center gap-gutter-xs');
        var isSelected = state.compareIds.indexOf(p.id) !== -1;
        var cmpBtn = el(
          'button',
          isSelected
            ? 'flex-1 min-h-[40px] px-gutter-sm py-gutter-xs rounded-md bg-light-primary text-light-on-primary font-label text-label-md transition-colors duration-state-change'
            : 'flex-1 min-h-[40px] px-gutter-sm py-gutter-xs rounded-md bg-light-secondary-container text-light-on-secondary-container font-label text-label-md hover:bg-light-surface-container-high transition-colors duration-state-change',
          isSelected ? 'Added to compare' : 'Add to compare'
        );
        cmpBtn.type = 'button';
        cmpBtn.addEventListener('click', function () {
          if (isSelected) {
            state.compareIds = state.compareIds.filter(function (cid) { return cid !== p.id; });
          } else {
            if (state.compareIds.length >= 4) {
              showTrayWarning('You can compare up to four products.');
              return;
            }
            if (state.compareIds.length > 0) {
              var first = productCacheById[state.compareIds[0]];
              if (first && first.category !== p.category) {
                showTrayWarning('Compare products from the same category (' + (CATEGORY_LABELS[first.category] || first.category) + ').');
                return;
              }
            }
            state.compareIds.push(p.id);
          }
          saveState();
          renderTray();
          renderProducts(currentFilteredProducts);
        });

        var detailsBtn = el('button', 'min-h-[40px] px-gutter-sm py-gutter-xs rounded-md border border-light-outline-variant text-light-on-surface-variant font-label text-label-sm hover:border-light-primary hover:text-light-primary transition-colors duration-state-change', 'Specs');
        detailsBtn.type = 'button';
        detailsBtn.setAttribute('aria-label', 'View specifications for ' + p.name);
        detailsBtn.addEventListener('click', function () { openProductModal(p.id); });

        var wishBtn = el('button', 'min-h-[40px] w-[40px] inline-flex items-center justify-center rounded-md border border-light-outline-variant text-light-on-surface-variant hover:border-light-error transition-colors duration-state-change shrink-0');
        wishBtn.type = 'button';
        var isWished = wishlistIdSet.has(p.id);
        wishBtn.setAttribute('aria-label', (isWished ? 'Remove ' : 'Save ') + p.name + (isWished ? ' from wishlist' : ' to wishlist'));
        wishBtn.setAttribute('aria-pressed', isWished ? 'true' : 'false');
        wishBtn.appendChild(makeIcon(isWished ? 'favorite' : 'favorite_border', isWished ? 'text-[18px] text-light-error' : 'text-[18px]'));
        wishBtn.addEventListener('click', async function () {
          await toggleWishlist(p);
          renderProducts(currentFilteredProducts);
        });

        footer.appendChild(cmpBtn);
        footer.appendChild(wishBtn);
        footer.appendChild(detailsBtn);
        card.appendChild(top);
        card.appendChild(footer);
        productGrid.appendChild(card);
      });
    }

    var brandSelect = document.getElementById('brand-select');
    var minPriceInput = document.getElementById('min-price-input');
    var sortSelect = document.getElementById('sort-select');
    var resetFiltersBtn = document.getElementById('reset-filters-btn');
    var suggestList = document.getElementById('search-suggestions');
    var qRecBanner = document.getElementById('query-recommend-banner');
    var qRecText = document.getElementById('query-recommend-text');
    var qRecViewBtn = document.getElementById('query-recommend-view-btn');

    async function refreshBrandsDropdown() {
      if (!brandSelect) return;
      var prev = brandSelect.value;
      try {
        var res = await window.SmartCartAPI.getBrands(state.category);
        brandSelect.textContent = '';
        var allOpt = el('option', '', 'All brands');
        allOpt.value = '';
        brandSelect.appendChild(allOpt);
        (res.brands || []).forEach(function (b) {
          var opt = el('option', '', b);
          opt.value = b;
          brandSelect.appendChild(opt);
        });
        if (prev && (res.brands || []).indexOf(prev) !== -1) brandSelect.value = prev;
      } catch (_e) {}
    }

    async function refreshQueryRecommendation() {
      if (!qRecBanner || !qRecText) return;
      var q = state.search.trim();
      if (!q) {
        qRecBanner.hidden = true;
        return;
      }
      try {
        var rec = await window.SmartCartAPI.recommendQuery({
          q: q,
          category: state.category,
          budget: state.budget
        });
        qRecText.textContent = rec.summary || '';
        qRecBanner.hidden = false;
        if (rec.best_value && qRecViewBtn) {
          qRecViewBtn.hidden = false;
          qRecViewBtn.onclick = function () { openProductModal(rec.best_value.id); };
        } else if (qRecViewBtn) {
          qRecViewBtn.hidden = true;
        }
      } catch (_e) {
        qRecBanner.hidden = true;
      }
    }

    async function fetchAndRenderProducts() {
      statusEl.textContent = 'Loading products...';
      try {
        var poolParams = state.category === 'all' ? {} : { category: state.category };
        var poolRes = await window.SmartCartAPI.getProducts(poolParams);
        currentCategoryPool = poolRes.products || [];
        currentCategoryPool.forEach(function (p) { productCacheById[p.id] = p; });

        var filterParams = Object.assign({}, poolParams);
        if (state.search.trim()) filterParams.q = state.search.trim();
        if (brandSelect && brandSelect.value) filterParams.brand = brandSelect.value;
        if (minPriceInput && minPriceInput.value.trim() !== '') {
          var mp = Number(minPriceInput.value.trim());
          if (!isNaN(mp) && mp >= 0) filterParams.min_price = mp;
        }
        if (sortSelect && sortSelect.value && sortSelect.value !== 'default') {
          filterParams.sort = sortSelect.value;
        }

        var hasExtraFilters = Boolean(filterParams.q || filterParams.brand || filterParams.min_price !== undefined || filterParams.sort);
        if (hasExtraFilters) {
          var filteredRes = await window.SmartCartAPI.getProducts(filterParams);
          currentFilteredProducts = filteredRes.products || [];
        } else {
          currentFilteredProducts = currentCategoryPool.slice();
        }
        renderTray();
        renderProducts(currentFilteredProducts);
        refreshQueryRecommendation();
      } catch (err) {
        statusEl.textContent = err.message;
        productGrid.textContent = '';
        productGrid.appendChild(makeErrorCard(err.message));
      }
    }

    function hideSuggestions() {
      if (suggestList) suggestList.hidden = true;
    }

    async function updateSuggestions() {
      if (!suggestList) return;
      var q = searchInput.value.trim();
      if (q.length < 1) {
        hideSuggestions();
        return;
      }
      try {
        var res = await window.SmartCartAPI.suggestProducts(q);
        var items = res.suggestions || [];
        suggestList.textContent = '';
        if (items.length === 0) {
          hideSuggestions();
          return;
        }
        items.forEach(function (item) {
          var li = el('li', 'px-gutter-md py-2 cursor-pointer hover:bg-light-surface-container-low flex items-center justify-between gap-2');
          li.setAttribute('role', 'option');
          var left = el('div', 'flex flex-col');
          left.appendChild(el('span', 'font-label text-label-md text-light-on-surface', item.name));
          left.appendChild(el('span', 'font-label text-label-sm text-light-on-surface-variant', item.brand + ' · ' + (CATEGORY_LABELS[item.category] || item.category)));
          li.appendChild(left);
          li.appendChild(el('span', 'font-label text-label-sm text-light-primary tabular-nums shrink-0', formatINR(item.price)));
          li.addEventListener('mousedown', function (e) {
            e.preventDefault();
            searchInput.value = item.name;
            state.search = item.name;
            saveState();
            hideSuggestions();
            fetchAndRenderProducts();
          });
          suggestList.appendChild(li);
        });
        suggestList.hidden = false;
      } catch (_e) {
        hideSuggestions();
      }
    }

    if (brandSelect) {
      brandSelect.addEventListener('change', fetchAndRenderProducts);
    }
    if (minPriceInput) {
      var minTimer = null;
      minPriceInput.addEventListener('input', function () {
        clearTimeout(minTimer);
        minTimer = setTimeout(function () {
          if (minPriceInput.validity && minPriceInput.validity.badInput) {
            showToast('Enter a valid number for minimum price.', 'error');
            minPriceInput.setAttribute('aria-invalid', 'true');
            return;
          }
          var rawMin = minPriceInput.value.trim();
          if (rawMin !== '' && (isNaN(Number(rawMin)) || Number(rawMin) < 0)) {
            showToast('Minimum price cannot be negative.', 'error');
            minPriceInput.setAttribute('aria-invalid', 'true');
            return;
          }
          minPriceInput.removeAttribute('aria-invalid');
          fetchAndRenderProducts();
        }, 200);
      });
    }
    if (sortSelect) {
      sortSelect.addEventListener('change', fetchAndRenderProducts);
    }
    if (resetFiltersBtn) {
      resetFiltersBtn.addEventListener('click', function () {
        state.category = 'all';
        state.search = '';
        state.preferences = [];
        catSelect.value = 'all';
        searchInput.value = '';
        if (brandSelect) brandSelect.value = '';
        if (minPriceInput) minPriceInput.value = '';
        if (sortSelect) sortSelect.value = 'default';
        saveState();
        hideSuggestions();
        renderPreferences();
        refreshBrandsDropdown();
        fetchAndRenderProducts();
        showToast('Filters reset.', 'info');
      });
    }
    searchInput.addEventListener('blur', function () {
      setTimeout(hideSuggestions, 150);
    });

    async function hydrateTrayNames() {
      var missing = state.compareIds.filter(function (id) { return !productCacheById[id]; });
      await Promise.all(
        missing.map(function (id) {
          return window.SmartCartAPI.getProduct(id)
            .then(function (data) { if (data && data.product) productCacheById[id] = data.product; })
            .catch(function () {
              state.compareIds = state.compareIds.filter(function (cid) { return cid !== id; });
              saveState();
            });
        })
      );
      renderTray();
    }

    // Wire inputs
    catSelect.value = state.category;
    searchInput.value = state.search;
    sanitizePreferencesForCategory();
    updateBudgetUI();

    var searchTimer = null;
    searchInput.addEventListener('input', function () {
      state.search = searchInput.value;
      saveState();
      updateSuggestions();
      clearTimeout(searchTimer);
      searchTimer = setTimeout(fetchAndRenderProducts, 180);
    });

    catSelect.addEventListener('change', function () {
      state.category = catSelect.value;
      state.preferences = state.category === 'all'
        ? []
        : (APP_CONFIG.categoryFeatures[state.category] || []).slice(0, 2);
      if (brandSelect) brandSelect.value = '';
      saveState();
      renderPreferences();
      refreshBrandsDropdown();
      fetchAndRenderProducts();
    });

    function handleBudgetChange(rawVal, source) {
      var trimmed = String(rawVal).trim();
      if (trimmed === '') {
        state.budget = null;
        budgetError.hidden = true;
        budgetInput.removeAttribute('aria-invalid');
        budgetDisplay.textContent = 'No budget limit';
        saveState();
        renderProducts(currentFilteredProducts);
        refreshQueryRecommendation();
        return;
      }
      var num = Number(trimmed);
      if (isNaN(num) || !isFinite(num) || num <= 0) {
        budgetErrorText.textContent = 'Enter a budget greater than zero.';
        budgetError.hidden = false;
        budgetInput.setAttribute('aria-invalid', 'true');
        return;
      }
      if (num > 10000000) {
        budgetErrorText.textContent = 'Budget cannot exceed ₹1,00,00,000.';
        budgetError.hidden = false;
        budgetInput.setAttribute('aria-invalid', 'true');
        return;
      }
      budgetError.hidden = true;
      budgetInput.removeAttribute('aria-invalid');
      state.budget = num;
      if (source !== 'input') budgetInput.value = String(num);
      budgetSlider.value = String(Math.min(120000, Math.max(2000, num)));
      budgetDisplay.textContent = formatINR(num);
      saveState();
      renderProducts(currentFilteredProducts);
      refreshQueryRecommendation();
    }

    budgetInput.addEventListener('input', function () {
      if (budgetInput.validity && budgetInput.validity.badInput) {
        budgetErrorText.textContent = 'Enter a numeric budget greater than zero.';
        budgetError.hidden = false;
        budgetInput.setAttribute('aria-invalid', 'true');
        return;
      }
      handleBudgetChange(budgetInput.value, 'input');
    });
    budgetSlider.addEventListener('input', function () { handleBudgetChange(budgetSlider.value, 'slider'); });
    clearBudgetBtn.addEventListener('click', function () {
      budgetInput.value = '';
      handleBudgetChange('', 'button');
    });

    ['affordability', 'rating', 'features', 'preference'].forEach(function (key) {
      var slider = document.getElementById('weight-' + key);
      var valEl = document.getElementById('weight-' + key + '-val');
      slider.value = String(state.weights[key]);
      valEl.textContent = state.weights[key] + ' / 5';
      slider.addEventListener('input', function () {
        state.weights[key] = parseInt(slider.value, 10);
        valEl.textContent = state.weights[key] + ' / 5';
        saveState();
        renderProducts(currentFilteredProducts);
      });
    });

    if (recBtn) {
      recBtn.addEventListener('click', function (e) {
        var raw = budgetInput.value.trim();
        if (raw !== '' && (isNaN(Number(raw)) || Number(raw) <= 0)) {
          e.preventDefault();
          budgetErrorText.textContent = 'Enter a budget greater than zero.';
          budgetError.hidden = false;
          budgetInput.setAttribute('aria-invalid', 'true');
          budgetInput.focus();
          return;
        }
        saveState();
      });
    }

    renderPreferences();
    refreshBrandsDropdown();
    syncWishlistIds().then(fetchAndRenderProducts).then(hydrateTrayNames);
  }

  // ---------- PAGE: COMPARE (/compare) ----------
  function initComparePage() {
    var tableWrap = document.getElementById('compare-table');
    var chartWrap = document.getElementById('price-chart');
    var chartTitle = document.getElementById('price-chart-title');
    var statusEl = document.getElementById('status-message');

    // Allow reopening from query params (?ids=1,2,3&budget=30000)
    var qs = new URLSearchParams(window.location.search);
    if (qs.has('ids')) {
      var parsedIds = qs.get('ids').split(',').map(function (x) { return parseInt(x, 10); }).filter(function (x) { return !isNaN(x) && x > 0; });
      if (parsedIds.length >= 2 && parsedIds.length <= 4) {
        state.compareIds = parsedIds;
        var cb = qs.get('budget');
        state.budget = (!cb || cb === 'null') ? null : Number(cb);
        var cpf = qs.get('prefs');
        state.preferences = cpf ? cpf.split('|').filter(Boolean) : [];
        saveState();
      }
    }

    async function loadAndRender() {
      tableWrap.textContent = '';
      chartWrap.textContent = '';

      if (state.compareIds.length < 2) {
        statusEl.textContent = 'Select at least 2 products from the same category to compare.';
        tableWrap.appendChild(
          makeEmptyCard(
            'Not enough products selected',
            'Choose 2 to 4 products from the same category on the Home page to compare them side by side.',
            'Go to Home',
            '/'
          )
        );
        chartWrap.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', 'Select products to view price chart.'));
        return;
      }

      statusEl.textContent = 'Comparing selected products...';
      try {
        // Drop any deleted/stale IDs before calling /api/compare.
        var fetchedFirst = null;
        var validIds = [];
        for (var i = 0; i < state.compareIds.length; i++) {
          try {
            var prodRes = await window.SmartCartAPI.getProduct(state.compareIds[i]);
            if (prodRes && prodRes.product) {
              if (!fetchedFirst) fetchedFirst = prodRes.product;
              validIds.push(prodRes.product.id);
            }
          } catch (_missingErr) {
            // Skip deleted/missing ID.
          }
        }
        if (validIds.length !== state.compareIds.length) {
          state.compareIds = validIds;
          saveState();
        }
        if (!fetchedFirst || state.compareIds.length < 2) {
          statusEl.textContent = 'Some selected products are no longer available. Pick at least 2 products to compare.';
          tableWrap.appendChild(
            makeEmptyCard(
              'Not enough products selected',
              'Choose 2 to 4 products from the same category on the Home page to compare them side by side.',
              'Go to Home',
              '/'
            )
          );
          chartWrap.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', 'Select products to view price chart.'));
          return;
        }
        var firstProd = fetchedFirst;
        var validFeats = APP_CONFIG.categoryFeatures[firstProd.category] || [];
        var cleanPrefs = state.preferences.filter(function (f) { return validFeats.indexOf(f) !== -1; });

        var data = await window.SmartCartAPI.compare({
          ids: state.compareIds,
          budget: state.budget,
          preferences: cleanPrefs,
          weights: state.weights
        });

        var products = data.products || [];
        var diffMap = {};
        (data.price_differences || []).forEach(function (d) { diffMap[d.id] = d.above_cheapest; });

        var catLabel = CATEGORY_LABELS[firstProd.category] || firstProd.category;
        var budgetText = state.budget !== null ? ' against your ' + formatINR(state.budget) + ' budget' : ' (no budget limit)';
        statusEl.textContent = 'Comparing ' + products.length + ' ' + catLabel.toLowerCase() + budgetText + '. Best value in each row is highlighted.';
        if (chartTitle) {
          chartTitle.textContent = state.budget !== null
            ? 'Price chart (against ' + formatINR(state.budget) + ' budget)'
            : 'Price chart';
        }

        // Build comparison table
        var minPrice = Math.min.apply(null, products.map(function (p) { return p.price; }));
        var maxRating = Math.max.apply(null, products.map(function (p) { return p.rating; }));
        var maxScore = Math.max.apply(null, products.map(function (p) { return p.score; }));
        var maxVal = Math.max.apply(null, products.map(function (p) { return p.value_score; }));

        var table = el('table', 'w-full text-left border-collapse min-w-[680px]');
        var thead = el('thead', 'bg-light-surface-container-low border-b border-light-outline-variant');
        var headRow = el('tr');
        var attrTh = el('th', 'p-gutter-md font-label text-label-md text-light-on-surface-variant w-44', 'Attribute');
        attrTh.scope = 'col';
        headRow.appendChild(attrTh);

        products.forEach(function (p) {
          var th = el('th', 'p-gutter-md align-top');
          th.scope = 'col';
          var wrap = el('div', 'flex items-start justify-between gap-gutter-sm');
          var info = el('div', 'flex flex-col gap-1');
          var badgeRow = el('div', 'flex flex-wrap items-center gap-1');
          var b = makeBadge(p.badge);
          if (b) badgeRow.appendChild(b);
          if (!p.is_sample) badgeRow.appendChild(makeOriginPill(false));
          if (badgeRow.childNodes.length) info.appendChild(badgeRow);
          var titleBtn = el('button', 'text-left font-title text-title-md text-light-on-surface hover:text-light-primary', p.name);
          titleBtn.type = 'button';
          titleBtn.addEventListener('click', function () { openProductModal(p.id); });
          info.appendChild(titleBtn);
          info.appendChild(el('div', 'font-body text-body-md text-light-on-surface-variant', p.brand));

          var rmBtn = el('button', 'inline-flex items-center justify-center w-8 h-8 rounded-full bg-light-surface-container text-light-on-surface-variant hover:bg-light-error-container hover:text-light-on-error-container shrink-0');
          rmBtn.type = 'button';
          rmBtn.setAttribute('aria-label', 'Remove ' + p.name);
          rmBtn.appendChild(makeIcon('close', 'text-[18px]'));
          rmBtn.addEventListener('click', function () {
            state.compareIds = state.compareIds.filter(function (cid) { return cid !== p.id; });
            saveState();
            loadAndRender();
          });

          wrap.appendChild(info);
          wrap.appendChild(rmBtn);
          th.appendChild(wrap);
          headRow.appendChild(th);
        });
        thead.appendChild(headRow);
        table.appendChild(thead);

        var tbody = el('tbody', 'divide-y divide-light-outline-variant');
        function addRow(label, cellBuilder) {
          var tr = el('tr');
          var th = el('th', 'p-gutter-md font-label text-label-md text-light-on-surface-variant align-top', label);
          th.scope = 'row';
          tr.appendChild(th);
          products.forEach(function (p) { tr.appendChild(cellBuilder(p)); });
          tbody.appendChild(tr);
        }

        addRow('Price', function (p) {
          var isMin = p.price === minPrice;
          var td = el('td', isMin
            ? 'p-gutter-md bg-success-container/60 font-headline text-title-lg text-on-success-container tabular-nums'
            : 'p-gutter-md font-headline text-title-lg text-light-on-surface tabular-nums');
          td.appendChild(document.createTextNode(formatINR(p.price)));
          td.appendChild(el('span', 'block font-label text-label-sm font-normal opacity-80', p.is_sample ? 'Sample price' : 'Custom price'));
          if (isMin) td.appendChild(el('span', 'block font-label text-label-sm', 'Lowest price'));
          if (p.over_budget && state.budget !== null) {
            td.appendChild(el('span', 'block font-label text-label-sm text-light-error', 'Over budget (+' + formatINR(p.price - state.budget) + ')'));
          }
          return td;
        });

        addRow('Above cheapest', function (p) {
          var diff = diffMap[p.id] || 0;
          return diff === 0
            ? el('td', 'p-gutter-md font-label text-label-md text-on-success-container tabular-nums', '₹0 (Cheapest)')
            : el('td', 'p-gutter-md font-body text-body-md text-light-on-surface tabular-nums', '+' + formatINR(diff));
        });

        addRow('Rating (0–5)', function (p) {
          var isMax = p.rating === maxRating;
          return el(
            'td',
            isMax
              ? 'p-gutter-md bg-success-container/60 font-label text-label-lg text-on-success-container tabular-nums'
              : 'p-gutter-md font-body text-body-md text-light-on-surface tabular-nums',
            '★ ' + Number(p.rating).toFixed(1) + (isMax ? ' · Highest' : '')
          );
        });

        addRow('Decision score', function (p) {
          var isMax = p.score === maxScore;
          return el(
            'td',
            isMax
              ? 'p-gutter-md bg-success-container/60 font-label text-label-lg text-on-success-container tabular-nums'
              : 'p-gutter-md font-body text-body-md text-light-on-surface tabular-nums',
            Number(p.score).toFixed(1) + ' / 100' + (isMax ? ' · Best' : '')
          );
        });

        addRow('Value score', function (p) {
          var isMax = p.value_score === maxVal;
          return el(
            'td',
            isMax
              ? 'p-gutter-md bg-success-container/60 font-label text-label-lg text-on-success-container tabular-nums'
              : 'p-gutter-md font-body text-body-md text-light-on-surface tabular-nums',
            Number(p.value_score).toFixed(1) + ' / 100' + (isMax ? ' · Best value' : '')
          );
        });

        addRow('Key features', function (p) {
          return el('td', 'p-gutter-md font-body text-body-md text-light-on-surface', (p.features || []).join(', '));
        });

        // Dynamic spec rows across compared products
        var specKeys = [];
        products.forEach(function (p) {
          Object.keys(p.specs || {}).forEach(function (k) {
            if (specKeys.indexOf(k) === -1) specKeys.push(k);
          });
        });
        specKeys.forEach(function (k) {
          addRow(k, function (p) {
            return el('td', 'p-gutter-md font-body text-body-md text-light-on-surface-variant', (p.specs && p.specs[k]) ? p.specs[k] : '—');
          });
        });

        addRow('Pros', function (p) {
          var td = el('td', 'p-gutter-md font-body text-body-md text-on-success-container align-top');
          (p.pros || []).forEach(function (item) { td.appendChild(el('div', '', '+ ' + item)); });
          return td;
        });

        addRow('Cons', function (p) {
          var td = el('td', 'p-gutter-md font-body text-body-md text-light-on-surface-variant align-top');
          (p.cons || []).forEach(function (item) { td.appendChild(el('div', '', '− ' + item)); });
          return td;
        });

        table.appendChild(tbody);
        tableWrap.appendChild(table);

        // Render price comparison bar chart with text values (FR-18)
        var maxChartVal = Math.max.apply(
          null,
          products.map(function (p) { return p.price; }).concat(state.budget ? [state.budget] : [1])
        );
        products.forEach(function (p) {
          var pct = Math.min(100, Math.round((p.price / maxChartVal) * 100));
          var row = el('div', 'flex flex-col gap-1');
          var topRow = el('div', 'flex flex-wrap justify-between gap-2 font-label text-label-md');
          topRow.appendChild(el('span', 'text-light-on-surface', p.name));

          var note = '';
          var barColor = 'bg-light-primary';
          if (p.over_budget && state.budget !== null) {
            note = ' (Over budget by ' + formatINR(p.price - state.budget) + ')';
            barColor = 'bg-light-error';
          } else if (p.price === minPrice) {
            note = ' (Cheapest)';
            barColor = 'bg-warning';
          } else if (state.budget !== null) {
            note = ' (Saves ' + formatINR(state.budget - p.price) + ' vs budget)';
            barColor = 'bg-success';
          }
          topRow.appendChild(el('span', 'text-light-on-surface tabular-nums', formatINR(p.price) + note));

          var track = el('div', 'w-full h-4 rounded-full bg-light-surface-container-high overflow-hidden');
          var bar = el('div', 'h-full rounded-full ' + barColor);
          bar.style.width = pct + '%';
          track.appendChild(bar);
          row.appendChild(topRow);
          row.appendChild(track);
          chartWrap.appendChild(row);
        });
      } catch (err) {
        statusEl.textContent = err.message;
        tableWrap.appendChild(makeErrorCard(err.message));
      }
    }

    document.querySelectorAll('.quick-compare-btn').forEach(function (btn) {
      btn.addEventListener('click', async function () {
        var cat = btn.getAttribute('data-quick-category');
        if (!cat) return;
        statusEl.textContent = 'Loading ' + (CATEGORY_LABELS[cat] || cat) + ' to compare...';
        try {
          var res = await window.SmartCartAPI.getProducts({ category: cat });
          var items = (res.products || []).slice(0, 4);
          if (items.length < 2) {
            statusEl.textContent = 'Not enough products in this category to compare.';
            return;
          }
          state.category = cat;
          state.compareIds = items.map(function (p) { return p.id; });
          saveState();
          loadAndRender();
        } catch (err) {
          statusEl.textContent = err.message;
        }
      });
    });

    loadAndRender();
  }

  // ---------- PAGE: RECOMMENDATION (/recommendation) ----------
  function initRecommendPage() {
    var panel = document.getElementById('recommend-panel');
    var statusEl = document.getElementById('status-message');
    var recCatSelect = document.getElementById('recommend-category-select');

    // Allow reopening from query params (?category=phones&budget=30000&prefs=...)
    var qs = new URLSearchParams(window.location.search);
    if (qs.has('category') && CATEGORY_LABELS[qs.get('category')]) {
      state.category = qs.get('category');
      var b = qs.get('budget');
      state.budget = (!b || b === 'null') ? null : Number(b);
      var pf = qs.get('prefs');
      state.preferences = pf ? pf.split('|').filter(Boolean) : [];
      saveState();
    }

    var activeRecCategory = (state.category && state.category !== 'all' && CATEGORY_LABELS[state.category])
      ? state.category
      : 'phones';

    if (recCatSelect) {
      recCatSelect.value = activeRecCategory;
      recCatSelect.addEventListener('change', function () {
        activeRecCategory = recCatSelect.value;
        state.category = activeRecCategory;
        var valid = APP_CONFIG.categoryFeatures[activeRecCategory] || [];
        state.preferences = state.preferences.filter(function (f) { return valid.indexOf(f) !== -1; });
        saveState();
        loadRecommendation();
      });
    }

    function addBreakdownBar(container, label, value, colorClass) {
      var wrap = el('div', 'flex flex-col gap-1');
      var top = el('div', 'flex justify-between font-label text-label-md');
      top.appendChild(el('span', '', label));
      top.appendChild(
        el(
          'span',
          'tabular-nums ' + (value === null ? 'text-light-on-surface-variant' : 'text-light-on-surface'),
          value === null ? 'Not used' : Number(value).toFixed(1) + ' / 100'
        )
      );
      var track = el('div', 'w-full h-2.5 rounded-full bg-light-surface-container-high overflow-hidden');
      var bar = el('div', 'h-full rounded-full ' + (value === null ? 'bg-light-outline-variant' : colorClass));
      bar.style.width = value === null ? '0%' : Math.min(100, Math.max(0, value)) + '%';
      track.appendChild(bar);
      wrap.appendChild(top);
      wrap.appendChild(track);
      container.appendChild(wrap);
    }

    async function loadRecommendation() {
      panel.textContent = '';
      statusEl.textContent = 'Calculating recommendation...';
      var validFeats = APP_CONFIG.categoryFeatures[activeRecCategory] || [];
      var cleanPrefs = state.preferences.filter(function (f) { return validFeats.indexOf(f) !== -1; });

      try {
        var data = await window.SmartCartAPI.recommend({
          category: activeRecCategory,
          budget: state.budget,
          preferences: cleanPrefs,
          weights: state.weights
        });

        var catName = CATEGORY_LABELS[activeRecCategory] || activeRecCategory;
        var bText = state.budget !== null ? ' under ' + formatINR(state.budget) : ' with no budget limit';
        var pText = cleanPrefs.length > 0 ? ' and ' + cleanPrefs.length + ' selected preference' + (cleanPrefs.length > 1 ? 's' : '') : '';
        statusEl.textContent = 'Calculated for ' + catName + bText + pText + '.';

        // FR-25: Nothing fits within budget -> show closest option + extra amount needed.
        if (!data.best) {
          var closest = data.closest;
          var card = el('article', 'lg:col-span-12 p-gutter-xl rounded-lg bg-light-surface-container-lowest border-2 border-warning flex flex-col gap-gutter-md');
          var badge = el('span', 'inline-flex items-center gap-1 px-gutter-sm py-1 rounded-full bg-warning-container text-on-warning-container font-label text-label-sm w-fit');
          badge.appendChild(makeIcon('payments', 'text-[16px]'));
          badge.appendChild(el('span', '', 'No product fits within your budget'));
          card.appendChild(badge);
          card.appendChild(el('h2', 'font-headline text-headline-lg text-light-on-surface', closest ? 'Closest option: ' + closest.product.name : 'No products found'));
          (data.explanation || []).forEach(function (line) {
            card.appendChild(el('p', 'font-body text-body-lg text-light-on-surface-variant', line));
          });
          if (closest) {
            var cp = closest.product;
            var meta = el('div', 'grid grid-cols-1 sm:grid-cols-3 gap-gutter-md pt-gutter-md border-t border-light-outline-variant');
            var c1 = el('div');
            c1.appendChild(el('div', 'font-label text-label-sm text-light-on-surface-variant', 'Lowest price option'));
            c1.appendChild(el('div', 'font-headline text-headline-md text-light-on-surface tabular-nums', formatINR(cp.price)));
            var c2 = el('div');
            c2.appendChild(el('div', 'font-label text-label-sm text-light-on-surface-variant', 'Extra amount needed'));
            c2.appendChild(el('div', 'font-headline text-headline-md text-warning tabular-nums', '+' + formatINR(closest.extra_needed)));
            var c3 = el('div', 'flex items-end');
            var raiseBtn = el('button', 'px-gutter-md py-gutter-sm min-h-[42px] rounded-md bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container', 'Raise budget to ' + formatINR(cp.price));
            raiseBtn.type = 'button';
            raiseBtn.addEventListener('click', function () {
              state.budget = cp.price;
              saveState();
              loadRecommendation();
            });
            c3.appendChild(raiseBtn);
            meta.appendChild(c1);
            meta.appendChild(c2);
            meta.appendChild(c3);
            card.appendChild(meta);
          }
          panel.appendChild(card);
          return;
        }

        // Main Winner Card
        var best = data.best;
        var bd = best.breakdown || {};
        var effWeights = effectiveWeightPercentages(
          bd.affordability !== null && bd.affordability !== undefined,
          bd.preference !== null && bd.preference !== undefined
        );

        var winnerCard = el('article', 'lg:col-span-7 p-gutter-xl rounded-lg bg-light-surface-container-lowest border-2 border-light-primary shadow-sm flex flex-col gap-gutter-lg');
        var header = el('header', 'flex flex-wrap items-start justify-between gap-gutter-md');
        var hLeft = el('div', 'flex flex-col gap-gutter-xs');
        var winBadge = el('span', 'inline-flex items-center gap-1 px-gutter-sm py-1 rounded-full bg-success-container text-on-success-container font-label text-label-sm w-fit');
        winBadge.appendChild(makeIcon('verified', 'text-[16px]'));
        winBadge.appendChild(el('span', '', state.budget !== null ? 'Best choice within budget' : 'Best choice overall'));
        hLeft.appendChild(winBadge);
        var winTitle = el('button', 'text-left font-headline text-headline-lg text-light-on-surface hover:text-light-primary', best.name);
        winTitle.type = 'button';
        winTitle.addEventListener('click', function () { openProductModal(best.id); });
        hLeft.appendChild(winTitle);
        hLeft.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', best.brand + ' · ★ ' + Number(best.rating).toFixed(1) + ' / 5 · Value score ' + Number(best.value_score).toFixed(1) + ' / 100'));

        var hRight = el('div', 'flex flex-col items-end gap-1');
        hRight.appendChild(el('span', 'font-label text-label-sm text-light-on-surface-variant', 'Decision score'));
        hRight.appendChild(el('span', 'font-headline text-display-lg-mobile sm:text-display-lg text-light-primary tabular-nums', Number(best.score).toFixed(1)));
        hRight.appendChild(el('span', 'font-headline text-title-lg text-light-on-surface tabular-nums', formatINR(best.price)));

        header.appendChild(hLeft);
        header.appendChild(hRight);
        winnerCard.appendChild(header);

        // Score breakdown bars
        var breakdownBox = el('div', 'flex flex-col gap-gutter-md pt-gutter-md border-t border-light-outline-variant');
        breakdownBox.appendChild(el('h3', 'font-title text-title-md text-light-on-surface', 'Score breakdown'));
        addBreakdownBar(
          breakdownBox,
          effWeights.affordability !== null ? 'Price affordability (' + effWeights.affordability + '% weight)' : 'Price affordability (no budget set)',
          bd.affordability,
          'bg-light-primary'
        );
        addBreakdownBar(
          breakdownBox,
          'Customer rating (' + effWeights.rating + '% weight)',
          bd.rating,
          'bg-light-primary'
        );
        addBreakdownBar(
          breakdownBox,
          'Overall features (' + effWeights.features + '% weight)',
          bd.features,
          'bg-success'
        );
        addBreakdownBar(
          breakdownBox,
          effWeights.preference !== null ? 'Preference match (' + effWeights.preference + '% weight)' : 'Preference match (none selected)',
          bd.preference,
          'bg-success'
        );
        winnerCard.appendChild(breakdownBox);

        // Why this product
        var whyBox = el('div', 'p-gutter-md rounded-md bg-light-surface-container-low flex flex-col gap-gutter-sm');
        whyBox.appendChild(el('h3', 'font-title text-title-md text-light-on-surface', 'Why this product'));
        var whyList = el('ul', 'flex flex-col gap-gutter-xs font-body text-body-md text-light-on-surface');
        var overBudgetLines = [];
        (data.explanation || []).forEach(function (line) {
          if (line.indexOf('Over-budget option excluded:') === 0) {
            overBudgetLines.push(line);
            return;
          }
          var li = el('li', 'flex items-start gap-gutter-xs');
          li.appendChild(makeIcon('check_circle', 'text-success text-[18px] mt-0.5 shrink-0'));
          li.appendChild(el('span', '', line));
          whyList.appendChild(li);
        });
        whyBox.appendChild(whyList);
        winnerCard.appendChild(whyBox);

        // Action row
        var actRow = el('div', 'flex flex-wrap gap-gutter-sm');
        var detailsBtn = el('button', 'inline-flex items-center gap-1 px-gutter-md py-gutter-xs min-h-[40px] rounded-md bg-light-secondary-container text-light-on-secondary-container font-label text-label-md hover:bg-light-surface-container-high', 'View full specifications');
        detailsBtn.type = 'button';
        detailsBtn.addEventListener('click', function () { openProductModal(best.id); });
        actRow.appendChild(detailsBtn);
        if (data.alternatives && data.alternatives.length > 0) {
          var cmpBtn = el('button', 'inline-flex items-center gap-1 px-gutter-md py-gutter-xs min-h-[40px] rounded-md bg-light-primary text-light-on-primary font-label text-label-md hover:bg-light-primary-container', 'Compare with alternatives');
          cmpBtn.type = 'button';
          cmpBtn.addEventListener('click', function () {
            state.compareIds = [best.id].concat(data.alternatives.map(function (a) { return a.id; })).slice(0, 4);
            saveState();
            window.location.href = '/compare';
          });
          actRow.appendChild(cmpBtn);
        }
        winnerCard.appendChild(actRow);
        panel.appendChild(winnerCard);

        // Alternatives column
        var altCol = el('div', 'lg:col-span-5 flex flex-col gap-gutter-md');
        altCol.appendChild(el('h2', 'font-headline text-headline-md text-light-on-surface', 'Two alternatives to consider'));
        var alts = data.alternatives || [];
        if (alts.length === 0) {
          altCol.appendChild(el('p', 'p-gutter-md rounded-lg bg-light-surface-container-low border border-light-outline-variant font-body text-body-md text-light-on-surface-variant', 'No other products fit within this budget.'));
        } else {
          alts.forEach(function (alt) {
            var aCard = el('article', 'p-gutter-lg rounded-lg bg-light-surface-container-lowest border border-light-outline-variant flex flex-col gap-gutter-sm');
            var aTop = el('div', 'flex items-start justify-between gap-gutter-sm');
            var aLeft = el('div', 'flex flex-col gap-1');
            var aBadge = makeBadge(alt.badge);
            if (aBadge) aLeft.appendChild(aBadge);
            var aTitle = el('button', 'text-left font-headline text-title-lg text-light-on-surface hover:text-light-primary', alt.name);
            aTitle.type = 'button';
            aTitle.addEventListener('click', function () { openProductModal(alt.id); });
            aLeft.appendChild(aTitle);
            aLeft.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', alt.brand + ' · ★ ' + Number(alt.rating).toFixed(1)));

            var aRight = el('div', 'text-right');
            aRight.appendChild(el('div', 'font-headline text-title-lg text-light-primary tabular-nums', Number(alt.score).toFixed(1) + ' / 100'));
            aRight.appendChild(el('div', 'font-headline text-title-md text-light-on-surface tabular-nums', formatINR(alt.price)));
            aTop.appendChild(aLeft);
            aTop.appendChild(aRight);
            aCard.appendChild(aTop);

            var diff = best.price - alt.price;
            var diffText = diff > 0
              ? 'Saves ' + formatINR(diff) + ' compared to ' + best.name + ' and scores ' + Number(alt.value_score).toFixed(1) + ' / 100 on value per rupee.'
              : 'Costs ' + formatINR(Math.abs(diff)) + ' more than ' + best.name + ' with a value score of ' + Number(alt.value_score).toFixed(1) + ' / 100.';
            aCard.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', diffText));
            altCol.appendChild(aCard);
          });
        }

        overBudgetLines.forEach(function (note) {
          var notice = el('div', 'p-gutter-md rounded-lg bg-warning-container/50 border border-warning text-on-warning-container flex items-start gap-gutter-sm');
          notice.appendChild(makeIcon('payments', 'text-[20px] shrink-0 mt-0.5'));
          notice.appendChild(el('p', 'font-body text-body-md', note));
          altCol.appendChild(notice);
        });

        panel.appendChild(altCol);
      } catch (err) {
        statusEl.textContent = err.message;
        panel.appendChild(makeErrorCard(err.message));
      }
    }

    loadRecommendation();
  }

  // ---------- PAGE: CHAT (/chat) ----------
  function initChatPage() {
    var log = document.getElementById('chat-log');
    var form = document.getElementById('chat-form');
    var input = document.getElementById('chat-input');
    var sendBtn = document.getElementById('chat-send');
    var typing = document.getElementById('typing-indicator');
    var suggestionsWrap = document.getElementById('chat-suggestions');
    var statusEl = document.getElementById('status-message');

    function renderSuggestions(list) {
      if (!suggestionsWrap || !Array.isArray(list) || list.length === 0) return;
      suggestionsWrap.textContent = '';
      list.forEach(function (qText) {
        var btn = el('button', 'suggestion-chip px-gutter-md py-gutter-xs rounded-full bg-light-surface-container-lowest border border-light-outline-variant font-label text-label-md text-light-on-surface hover:border-light-primary hover:bg-light-surface-container-low transition-colors duration-state-change', qText);
        btn.type = 'button';
        btn.addEventListener('click', function () { sendQuestion(qText); });
        suggestionsWrap.appendChild(btn);
      });
    }

    function appendMessage(role, text, productIds) {
      var wrapper = el('div', role === 'user'
        ? 'flex flex-col items-end gap-1 self-end max-w-[85%]'
        : 'flex flex-col items-start gap-1 max-w-[85%]');
      wrapper.appendChild(el('span', 'font-label text-label-sm text-light-on-surface-variant', role === 'user' ? 'You' : 'SmartCart Assistant'));

      var bubble = el('div', role === 'user'
        ? 'p-gutter-md rounded-lg bg-light-primary text-light-on-primary font-body text-body-md'
        : 'p-gutter-md rounded-lg bg-light-surface-container-low border border-light-outline-variant font-body text-body-md text-light-on-surface flex flex-col gap-gutter-sm');
      bubble.appendChild(el('p', '', text));

      if (role === 'assistant' && Array.isArray(productIds) && productIds.length > 0) {
        var linksRow = el('div', 'flex flex-wrap gap-gutter-xs');
        productIds.forEach(function (pid) {
          var btn = el('button', 'inline-flex items-center gap-1 px-gutter-sm py-1 rounded-md bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm hover:bg-light-surface-container-high');
          btn.type = 'button';
          btn.appendChild(makeIcon('open_in_new', 'text-[16px]'));
          var labelSpan = el('span', '', 'View product #' + pid);
          btn.appendChild(labelSpan);
          btn.addEventListener('click', function () { openProductModal(pid); });
          linksRow.appendChild(btn);

          window.SmartCartAPI.getProduct(pid)
            .then(function (data) {
              if (data && data.product) labelSpan.textContent = 'Details: ' + data.product.name;
            })
            .catch(function () {});
        });
        bubble.appendChild(linksRow);
      }

      wrapper.appendChild(bubble);
      log.appendChild(wrapper);
      wrapper.scrollIntoView({ behavior: 'smooth', block: 'end' });
    }

    async function sendQuestion(question) {
      var trimmed = String(question || '').trim();
      if (!trimmed) {
        statusEl.textContent = 'Please type a question before sending.';
        input.focus();
        return;
      }
      if (trimmed.length > 500) {
        statusEl.textContent = 'Message must be 500 characters or fewer.';
        return;
      }

      appendMessage('user', trimmed, []);
      input.value = '';
      typing.hidden = false;
      sendBtn.disabled = true;

      try {
        var ctxCat = (state.category && state.category !== 'all') ? state.category : null;
        var validFeats = ctxCat ? (APP_CONFIG.categoryFeatures[ctxCat] || []) : [];
        var context = {
          category: ctxCat,
          budget: state.budget,
          preferences: state.preferences.filter(function (f) { return validFeats.indexOf(f) !== -1; }),
          ids: state.compareIds
        };
        var res = await window.SmartCartAPI.chat(trimmed, context);
        appendMessage('assistant', res.reply, res.product_ids || []);
        if (res.suggestions && res.suggestions.length > 0) {
          renderSuggestions(res.suggestions);
        }
        statusEl.textContent = 'Ask about budgets, value for money, or feature trade-offs.';
      } catch (err) {
        appendMessage('assistant', err.message, []);
        statusEl.textContent = err.message;
      } finally {
        typing.hidden = true;
        sendBtn.disabled = false;
      }
    }

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      sendQuestion(input.value);
    });

    document.querySelectorAll('.suggestion-chip').forEach(function (btn) {
      btn.addEventListener('click', function () {
        sendQuestion(btn.textContent);
      });
    });
  }

  // ---------- PAGE: HISTORY (/history) ----------
  function initHistoryPage() {
    var listEl = document.getElementById('history-list');
    var clearBtn = document.getElementById('clear-history');
    var confirmBox = document.getElementById('clear-confirm');
    var yesBtn = document.getElementById('confirm-yes');
    var noBtn = document.getElementById('confirm-no');
    var statusEl = document.getElementById('status-message');

    function renderEmpty() {
      listEl.textContent = '';
      listEl.appendChild(
        makeEmptyCard(
          'No saved history yet',
          'Comparisons and recommendations you run will appear here.',
          'Explore products',
          '/'
        )
      );
      clearBtn.disabled = true;
      clearBtn.classList.add('opacity-50', 'cursor-not-allowed');
    }

    function buildReopenUrl(item) {
      var req = item.request || {};
      var qs = new URLSearchParams();
      if (item.type === 'comparison') {
        var ids = (item.product_ids && item.product_ids.length) ? item.product_ids : (req.ids || []);
        qs.set('ids', ids.join(','));
        if (req.budget !== null && req.budget !== undefined) qs.set('budget', String(req.budget));
        if (Array.isArray(req.preferences) && req.preferences.length) qs.set('prefs', req.preferences.join('|'));
        return '/compare?' + qs.toString();
      }
      if (req.category) qs.set('category', req.category);
      if (req.budget !== null && req.budget !== undefined) qs.set('budget', String(req.budget));
      if (Array.isArray(req.preferences) && req.preferences.length) qs.set('prefs', req.preferences.join('|'));
      return '/recommendation?' + qs.toString();
    }

    async function loadHistory() {
      listEl.textContent = '';
      statusEl.textContent = 'Loading saved history...';
      try {
        var data = await window.SmartCartAPI.getHistory();
        var items = data.items || [];
        if (items.length === 0) {
          statusEl.textContent = 'No saved activity yet.';
          renderEmpty();
          return;
        }
        clearBtn.disabled = false;
        clearBtn.classList.remove('opacity-50', 'cursor-not-allowed');
        statusEl.textContent = 'Showing ' + items.length + ' saved ' + (items.length === 1 ? 'entry' : 'entries') + ', newest first.';

        items.forEach(function (item) {
          var card = el('article', 'p-gutter-lg rounded-lg bg-light-surface-container-lowest border border-light-outline-variant flex flex-wrap items-center justify-between gap-gutter-md');
          var left = el('div', 'flex flex-col gap-gutter-xs');
          var top = el('div', 'flex flex-wrap items-center gap-gutter-sm');
          var isComp = item.type === 'comparison';
          top.appendChild(
            el(
              'span',
              isComp
                ? 'inline-flex items-center px-gutter-sm py-0.5 rounded-full bg-success-container text-on-success-container font-label text-label-sm'
                : 'inline-flex items-center px-gutter-sm py-0.5 rounded-full bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm',
              isComp ? 'Comparison' : 'Recommendation'
            )
          );
          top.appendChild(el('span', 'font-label text-label-sm text-light-on-surface-variant tabular-nums', formatTimestamp(item.created_at)));
          left.appendChild(top);
          left.appendChild(el('h2', 'font-title text-title-md text-light-on-surface', item.summary));

          var req = item.request || {};
          var details = [];
          if (req.category) details.push(CATEGORY_LABELS[req.category] || req.category);
          if (req.budget !== null && req.budget !== undefined) details.push('Budget ' + formatINR(req.budget));
          if (Array.isArray(req.preferences) && req.preferences.length) details.push('Preferences: ' + req.preferences.join(', '));
          if (details.length) {
            left.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', details.join(' · ')));
          }

          var reopen = el('a', 'inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs min-h-[40px] rounded-md bg-light-secondary-container text-light-on-secondary-container font-label text-label-lg hover:bg-light-surface-container-high');
          reopen.href = buildReopenUrl(item);
          reopen.appendChild(el('span', '', 'Reopen'));
          reopen.appendChild(makeIcon('arrow_forward', 'text-[18px]'));

          card.appendChild(left);
          card.appendChild(reopen);
          listEl.appendChild(card);
        });
      } catch (err) {
        statusEl.textContent = err.message;
        listEl.appendChild(makeErrorCard(err.message));
      }
    }

    clearBtn.addEventListener('click', function () {
      if (!clearBtn.disabled) confirmBox.hidden = false;
    });
    noBtn.addEventListener('click', function () {
      confirmBox.hidden = true;
    });
    yesBtn.addEventListener('click', async function () {
      confirmBox.hidden = true;
      try {
        var res = await window.SmartCartAPI.clearHistory();
        renderEmpty();
        statusEl.textContent = 'History cleared (' + (res.deleted || 0) + ' removed).';
      } catch (err) {
        statusEl.textContent = err.message;
        listEl.appendChild(makeErrorCard(err.message));
      }
    });

    loadHistory();
  }

  // ---------- PAGE: DASHBOARD (/dashboard) ----------
  function initDashboardPage() {
    var kpisEl = document.getElementById('dashboard-kpis');
    var bestValEl = document.getElementById('dashboard-best-value');
    var topRatedEl = document.getElementById('dashboard-top-rated');
    var catsEl = document.getElementById('dashboard-categories');
    var recentEl = document.getElementById('dashboard-recent');
    var statusEl = document.getElementById('status-message');

    function makeKpiCard(label, value, sub, iconName, colorClass) {
      var card = el('div', 'p-gutter-lg rounded-lg bg-light-surface-container-lowest border border-light-outline-variant flex items-start justify-between gap-gutter-sm');
      var left = el('div', 'flex flex-col gap-1');
      left.appendChild(el('span', 'font-label text-label-md text-light-on-surface-variant', label));
      left.appendChild(el('span', 'font-headline text-headline-lg text-light-on-surface tabular-nums', String(value)));
      if (sub) left.appendChild(el('span', 'font-label text-label-sm text-light-on-surface-variant', sub));
      var iconBox = el('span', 'inline-flex items-center justify-center w-10 h-10 rounded-md shrink-0 ' + (colorClass || 'bg-light-secondary-container text-light-on-secondary-container'));
      iconBox.appendChild(makeIcon(iconName, 'text-[22px]'));
      card.appendChild(left);
      card.appendChild(iconBox);
      return card;
    }

    function renderHighlight(container, title, pillText, pillCls, prod, metricText) {
      container.textContent = '';
      var top = el('div', 'flex items-center justify-between gap-2');
      top.appendChild(el('span', 'px-gutter-sm py-0.5 rounded-full font-label text-label-sm ' + pillCls, pillText));
      top.appendChild(makeOriginPill(prod.is_sample));
      container.appendChild(top);
      container.appendChild(el('p', 'font-label text-label-sm text-light-on-surface-variant', title));
      var nameBtn = el('button', 'text-left font-headline text-headline-md text-light-on-surface hover:text-light-primary', prod.name);
      nameBtn.type = 'button';
      nameBtn.addEventListener('click', function () { openProductModal(prod.id); });
      container.appendChild(nameBtn);
      container.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant tabular-nums', prod.brand + ' · ' + (CATEGORY_LABELS[prod.category] || prod.category) + ' · ' + formatINR(prod.price) + ' · ★ ' + Number(prod.rating).toFixed(1) + ' / 5'));
      container.appendChild(el('p', 'font-label text-label-md text-light-primary tabular-nums', metricText));
    }

    async function loadDashboard() {
      try {
        var data = await window.SmartCartAPI.getDashboard();
        wishlistIdSet = new Set(data.wishlist_ids || []);
        updateNavWishlistBadge(data.wishlist_count);
        statusEl.textContent = 'Live overview across ' + data.total_products + ' catalog products.';

        kpisEl.textContent = '';
        kpisEl.appendChild(makeKpiCard('Total products', data.total_products, data.sample_products + ' sample · ' + data.custom_products + ' custom', 'inventory_2', 'bg-light-secondary-container text-light-on-secondary-container'));
        kpisEl.appendChild(makeKpiCard('Average price', formatINR(data.avg_price), 'Across all categories', 'payments', 'bg-success-container text-on-success-container'));
        kpisEl.appendChild(makeKpiCard('Saved wishlist', data.wishlist_count, 'Ready to compare', 'favorite', 'bg-light-error-container text-light-on-error-container'));
        kpisEl.appendChild(makeKpiCard('Saved decisions', data.history_count, 'Avg rating ★ ' + Number(data.avg_rating).toFixed(2), 'history', 'bg-warning-container text-on-warning-container'));

        if (data.best_value) {
          renderHighlight(
            bestValEl,
            'Best Value Highlight',
            'Best value',
            'bg-success-container text-on-success-container',
            data.best_value,
            'Value score: ' + Number(data.best_value.value_score).toFixed(1) + ' / 100'
          );
        } else {
          bestValEl.textContent = '';
          bestValEl.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', 'No products available yet to calculate best value.'));
        }
        if (data.top_rated) {
          renderHighlight(
            topRatedEl,
            'Highest Customer Rating',
            'Top rated',
            'bg-light-secondary-container text-light-on-secondary-container',
            data.top_rated,
            'Rating: ' + Number(data.top_rated.rating).toFixed(1) + ' / 5 · Decision score: ' + Number(data.top_rated.score).toFixed(1)
          );
        } else {
          topRatedEl.textContent = '';
          topRatedEl.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', 'No products available yet to highlight top rating.'));
        }

        catsEl.textContent = '';
        var maxCount = Math.max.apply(null, (data.categories || []).map(function (c) { return c.count; }).concat([1]));
        (data.categories || []).forEach(function (c) {
          var row = el('div', 'flex flex-col gap-1');
          var labelRow = el('div', 'flex flex-wrap justify-between gap-2 font-label text-label-md');
          labelRow.appendChild(el('span', 'text-light-on-surface', c.label));
          labelRow.appendChild(el('span', 'text-light-on-surface-variant tabular-nums', c.count + ' items · avg ' + formatINR(c.avg_price)));
          var track = el('div', 'w-full h-3 rounded-full bg-light-surface-container-high overflow-hidden');
          var bar = el('div', 'h-full rounded-full bg-light-primary');
          bar.style.width = Math.round((c.count / maxCount) * 100) + '%';
          track.appendChild(bar);
          row.appendChild(labelRow);
          row.appendChild(track);
          catsEl.appendChild(row);
        });

        recentEl.textContent = '';
        var rec = data.recent_history || [];
        if (rec.length === 0) {
          recentEl.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', 'No saved comparisons or recommendations yet.'));
        } else {
          rec.forEach(function (item) {
            var r = el('div', 'p-gutter-sm rounded-md bg-light-surface-container-low border border-light-outline-variant flex flex-col gap-0.5');
            r.appendChild(el('span', 'font-label text-label-sm text-light-primary capitalize', item.type));
            r.appendChild(el('span', 'font-body text-body-md text-light-on-surface', item.summary));
            r.appendChild(el('span', 'font-label text-label-sm text-light-on-surface-variant tabular-nums', formatTimestamp(item.created_at)));
            recentEl.appendChild(r);
          });
        }
      } catch (err) {
        statusEl.textContent = err.message;
        kpisEl.appendChild(makeErrorCard(err.message));
      }
    }

    loadDashboard();
  }

  // ---------- PAGE: WISHLIST (/wishlist) ----------
  function initWishlistPage() {
    var grid = document.getElementById('wishlist-grid');
    var statusEl = document.getElementById('status-message');

    async function loadWishlist() {
      grid.textContent = '';
      statusEl.textContent = 'Loading saved products...';
      try {
        var data = await window.SmartCartAPI.getWishlist();
        var items = data.items || [];
        wishlistIdSet = new Set(data.ids || []);
        updateNavWishlistBadge(data.count);

        if (items.length === 0) {
          statusEl.textContent = 'Your wishlist is empty.';
          grid.appendChild(
            makeEmptyCard(
              'No products saved yet',
              'Tap the heart icon on any product card to save it here for later comparison.',
              'Browse products',
              '/'
            )
          );
          return;
        }

        statusEl.textContent = 'Showing ' + items.length + ' saved ' + (items.length === 1 ? 'product' : 'products') + '.';
        items.forEach(function (p) {
          productCacheById[p.id] = p;
          var card = el('article', 'flex flex-col justify-between gap-gutter-md p-gutter-lg rounded-lg bg-light-surface-container-lowest border border-light-outline-variant');
          var top = el('div', 'flex flex-col gap-gutter-xs');
          var thumb = makeSafeProductImg(p.image_url, p.name, 'sc-product-thumb');
          if (thumb) top.appendChild(thumb);
          var meta = el('div', 'flex items-center justify-between gap-2');
          meta.appendChild(el('span', 'font-label text-label-md text-light-on-surface-variant', p.brand + ' · ' + (CATEGORY_LABELS[p.category] || p.category)));
          meta.appendChild(makeOriginPill(p.is_sample));
          top.appendChild(meta);
          var nameBtn = el('button', 'text-left font-headline text-title-lg text-light-on-surface hover:text-light-primary', p.name);
          nameBtn.type = 'button';
          nameBtn.addEventListener('click', function () { openProductModal(p.id); });
          top.appendChild(nameBtn);
          var priceRow = el('div', 'flex items-baseline justify-between gap-2');
          priceRow.appendChild(el('span', 'font-headline text-headline-md text-light-on-surface tabular-nums', formatINR(p.price)));
          priceRow.appendChild(el('span', 'font-label text-label-md text-light-on-surface-variant tabular-nums', '★ ' + Number(p.rating).toFixed(1) + ' / 5'));
          top.appendChild(priceRow);
          if (p.description) {
            top.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant sc-clamp-2', p.description));
          }

          var footer = el('div', 'pt-gutter-sm border-t border-light-outline-variant flex items-center gap-gutter-xs');
          var cmpBtn = el('button', 'flex-1 min-h-[38px] px-gutter-sm py-1 rounded-md bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm hover:bg-light-surface-container-high', 'Add to compare');
          cmpBtn.type = 'button';
          cmpBtn.addEventListener('click', function () {
            if (state.compareIds.indexOf(p.id) !== -1) {
              showToast(p.name + ' is already in your compare tray.', 'info');
              return;
            }
            if (state.compareIds.length >= 4) {
              showToast('You can compare up to four products.', 'error');
              return;
            }
            if (state.compareIds.length > 0 && productCacheById[state.compareIds[0]] && productCacheById[state.compareIds[0]].category !== p.category) {
              showToast('Compare products from the same category.', 'error');
              return;
            }
            state.compareIds.push(p.id);
            saveState();
            showToast('Added ' + p.name + ' to compare tray.', 'success');
          });
          var rmBtn = el('button', 'min-h-[38px] px-gutter-sm py-1 rounded-md border border-light-error/60 text-light-error font-label text-label-sm hover:bg-light-error-container', 'Remove');
          rmBtn.type = 'button';
          rmBtn.addEventListener('click', async function () {
            await toggleWishlist(p);
            loadWishlist();
          });
          footer.appendChild(cmpBtn);
          footer.appendChild(rmBtn);
          card.appendChild(top);
          card.appendChild(footer);
          grid.appendChild(card);
        });
      } catch (err) {
        statusEl.textContent = err.message;
        grid.appendChild(makeErrorCard(err.message));
      }
    }

    loadWishlist();
  }

  // ---------- PAGE: MANAGE PRODUCTS (/manage-products) ----------
  function initManageProductsPage() {
    var form = document.getElementById('custom-product-form');
    var formTitle = document.getElementById('product-form-title');
    var submitLabel = document.getElementById('prod-submit-label');
    var cancelEditBtn = document.getElementById('cancel-edit-btn');
    var editIdInput = document.getElementById('prod-edit-id');
    var nameInput = document.getElementById('prod-name');
    var catSelect = document.getElementById('prod-category');
    var brandInput = document.getElementById('prod-brand');
    var priceInput = document.getElementById('prod-price');
    var ratingInput = document.getElementById('prod-rating');
    var descInput = document.getElementById('prod-description');
    var imgInput = document.getElementById('prod-image-url');
    var linkInput = document.getElementById('prod-link');
    var featuresWrap = document.getElementById('prod-features-list');
    var formError = document.getElementById('prod-form-error');
    var listWrap = document.getElementById('custom-products-list');
    var countBadge = document.getElementById('custom-count-badge');
    var delBanner = document.getElementById('delete-confirm-banner');
    var delText = document.getElementById('delete-confirm-text');
    var delYes = document.getElementById('delete-confirm-yes');
    var delNo = document.getElementById('delete-confirm-no');

    var pendingDeleteId = null;

    function renderFeatureCheckboxes(selected) {
      featuresWrap.textContent = '';
      var chosen = Array.isArray(selected) ? selected : [];
      var feats = APP_CONFIG.categoryFeatures[catSelect.value] || [];
      feats.forEach(function (feat) {
        var label = el('label', 'inline-flex items-center gap-1 px-2.5 py-1 rounded-full border border-light-outline-variant bg-light-surface-container-low cursor-pointer font-label text-label-sm');
        var cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.value = feat;
        cb.checked = chosen.indexOf(feat) !== -1;
        cb.className = 'rounded border-light-outline text-light-primary focus:ring-light-primary';
        label.appendChild(cb);
        label.appendChild(el('span', '', feat));
        featuresWrap.appendChild(label);
      });
    }

    function getCheckedFeatures() {
      var out = [];
      featuresWrap.querySelectorAll('input[type="checkbox"]:checked').forEach(function (cb) {
        out.push(cb.value);
      });
      return out;
    }

    function resetForm() {
      form.reset();
      editIdInput.value = '';
      ratingInput.value = '4.0';
      formTitle.textContent = 'Add product';
      submitLabel.textContent = 'Add product';
      cancelEditBtn.hidden = true;
      formError.hidden = true;
      renderFeatureCheckboxes([]);
    }

    function startEdit(p) {
      editIdInput.value = String(p.id);
      nameInput.value = p.name;
      catSelect.value = p.category;
      brandInput.value = p.brand;
      priceInput.value = String(p.price);
      ratingInput.value = String(p.rating);
      descInput.value = p.description || '';
      imgInput.value = p.image_url || '';
      linkInput.value = p.product_link || '';
      renderFeatureCheckboxes(p.features || []);
      formTitle.textContent = 'Edit product';
      submitLabel.textContent = 'Save changes';
      cancelEditBtn.hidden = false;
      formError.hidden = true;
      nameInput.focus();
    }

    async function loadCustomProducts() {
      listWrap.textContent = '';
      try {
        var res = await window.SmartCartAPI.getProducts({});
        var custom = (res.products || []).filter(function (p) { return !p.is_sample; });
        countBadge.textContent = custom.length + ' custom';

        if (custom.length === 0) {
          listWrap.appendChild(
            makeEmptyCard(
              'No custom products yet',
              'Use the form on the left to add your own product records. They appear alongside sample products in search, comparison, wishlist, and recommendations.',
              null,
              null
            )
          );
          return;
        }

        custom.forEach(function (p) {
          var card = el('article', 'p-gutter-lg rounded-lg bg-light-surface-container-lowest border border-light-outline-variant flex flex-col gap-gutter-sm');
          var top = el('div', 'flex flex-wrap items-start justify-between gap-gutter-sm');
          var left = el('div', 'flex flex-col gap-1 min-w-0 flex-1');
          var meta = el('div', 'flex flex-wrap items-center gap-gutter-xs');
          meta.appendChild(makeOriginPill(false));
          meta.appendChild(el('span', 'font-label text-label-sm text-light-on-surface-variant', p.brand + ' · ' + (CATEGORY_LABELS[p.category] || p.category)));
          left.appendChild(meta);
          left.appendChild(el('h3', 'font-headline text-title-lg text-light-on-surface', p.name));
          if (p.description) left.appendChild(el('p', 'font-body text-body-md text-light-on-surface-variant', p.description));

          var right = el('div', 'text-right shrink-0');
          right.appendChild(el('div', 'font-headline text-title-lg text-light-on-surface tabular-nums', formatINR(p.price)));
          right.appendChild(el('div', 'font-label text-label-sm text-light-on-surface-variant tabular-nums', '★ ' + Number(p.rating).toFixed(1) + ' / 5'));
          top.appendChild(left);
          top.appendChild(right);
          card.appendChild(top);

          var thumb = makeSafeProductImg(p.image_url, p.name, 'w-full max-h-40 object-cover rounded-md border border-light-outline-variant');
          if (thumb) card.appendChild(thumb);

          var actions = el('div', 'pt-gutter-xs border-t border-light-outline-variant flex flex-wrap items-center gap-gutter-xs');
          var editBtn = el('button', 'px-gutter-md py-1.5 min-h-[38px] rounded-md bg-light-secondary-container text-light-on-secondary-container font-label text-label-sm hover:bg-light-surface-container-high', 'Edit');
          editBtn.type = 'button';
          editBtn.addEventListener('click', function () { startEdit(p); });
          var delBtn = el('button', 'px-gutter-md py-1.5 min-h-[38px] rounded-md border border-light-error/60 text-light-error font-label text-label-sm hover:bg-light-error-container', 'Delete');
          delBtn.type = 'button';
          delBtn.addEventListener('click', function () {
            pendingDeleteId = p.id;
            delText.textContent = 'Delete custom product "' + p.name + '"? This cannot be undone.';
            delBanner.hidden = false;
          });
          actions.appendChild(editBtn);
          actions.appendChild(delBtn);

          var safeLink = safeHttpUrl(p.product_link);
          if (safeLink) {
            var ext = el('a', 'ml-auto inline-flex items-center gap-1 px-gutter-sm py-1 font-label text-label-sm text-light-primary hover:underline', 'Open link');
            ext.href = safeLink;
            ext.target = '_blank';
            ext.rel = 'noopener noreferrer';
            actions.appendChild(ext);
          }

          card.appendChild(actions);
          listWrap.appendChild(card);
        });
      } catch (err) {
        listWrap.appendChild(makeErrorCard(err.message));
      }
    }

    catSelect.addEventListener('change', function () { renderFeatureCheckboxes([]); });
    cancelEditBtn.addEventListener('click', resetForm);

    delNo.addEventListener('click', function () {
      pendingDeleteId = null;
      delBanner.hidden = true;
    });
    delYes.addEventListener('click', async function () {
      if (!pendingDeleteId) return;
      var idToDelete = pendingDeleteId;
      pendingDeleteId = null;
      delBanner.hidden = true;
      try {
        await window.SmartCartAPI.deleteProduct(idToDelete);
        if (state.compareIds.indexOf(idToDelete) !== -1) {
          state.compareIds = state.compareIds.filter(function (cid) { return cid !== idToDelete; });
          saveState();
        }
        showToast('Custom product deleted.', 'success');
        if (editIdInput.value === String(idToDelete)) resetForm();
        syncWishlistIds();
        loadCustomProducts();
      } catch (err) {
        showToast(err.message, 'error');
      }
    });

    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      formError.hidden = true;
      if (priceInput.validity && priceInput.validity.badInput) {
        formError.textContent = 'Enter a numeric price greater than zero.';
        formError.hidden = false;
        priceInput.focus();
        return;
      }
      if (ratingInput.validity && ratingInput.validity.badInput) {
        formError.textContent = 'Rating must be a number between 0 and 5.';
        formError.hidden = false;
        ratingInput.focus();
        return;
      }
      var payload = {
        name: nameInput.value.trim(),
        category: catSelect.value,
        brand: brandInput.value.trim(),
        price: priceInput.value.trim() === '' ? null : Number(priceInput.value),
        rating: ratingInput.value.trim() === '' ? 4.0 : Number(ratingInput.value),
        description: descInput.value.trim(),
        image_url: imgInput.value.trim(),
        product_link: linkInput.value.trim(),
        features: getCheckedFeatures()
      };

      try {
        var editingId = editIdInput.value.trim();
        if (editingId) {
          await window.SmartCartAPI.updateProduct(editingId, payload);
          showToast('Product updated successfully.', 'success');
        } else {
          await window.SmartCartAPI.createProduct(payload);
          showToast('Custom product added!', 'success');
        }
        resetForm();
        loadCustomProducts();
      } catch (err) {
        formError.textContent = err.message;
        formError.hidden = false;
        showToast(err.message, 'error');
      }
    });

    renderFeatureCheckboxes([]);
    syncWishlistIds();
    loadCustomProducts();
  }

  // ---------- Bootstrap ----------
  var page = document.body.getAttribute('data-page');
  if (page === 'home') initHomePage();
  else if (page === 'dashboard') initDashboardPage();
  else if (page === 'compare') initComparePage();
  else if (page === 'recommendation') initRecommendPage();
  else if (page === 'wishlist') initWishlistPage();
  else if (page === 'manage') initManageProductsPage();
  else if (page === 'chat') initChatPage();
  else if (page === 'history') initHistoryPage();
  else syncWishlistIds();
})();
