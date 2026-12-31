/**
 * SmartCart AI — API client module (API-01 through API-07 + Part 3 extensions).
 * Every function returns parsed JSON or throws an Error with `.code` and `.field`.
 */
(function (global) {
  'use strict';

  function buildError(payload, status) {
    var info = payload && payload.error ? payload.error : null;
    var err = new Error(
      info && info.message
        ? info.message
        : 'Request failed (HTTP ' + status + '). Please try again.'
    );
    err.status = status;
    err.code = info && info.code ? info.code : 'server_error';
    err.field = info ? info.field : null;
    return err;
  }

  async function requestJson(url, options) {
    var fetchOpts = Object.assign(
      { headers: { Accept: 'application/json' } },
      options || {}
    );
    if (fetchOpts.body && typeof fetchOpts.body === 'object') {
      fetchOpts.headers = Object.assign(
        { 'Content-Type': 'application/json' },
        fetchOpts.headers
      );
      fetchOpts.body = JSON.stringify(fetchOpts.body);
    }

    var response = await fetch(url, fetchOpts);
    var data = null;
    try {
      data = await response.json();
    } catch (_e) {
      data = null;
    }

    if (!response.ok) {
      throw buildError(data, response.status);
    }
    return data;
  }

  var SmartCartAPI = {
    getProducts: function (params) {
      var qs = new URLSearchParams();
      if (params) {
        if (params.q) qs.set('q', params.q);
        if (params.category) qs.set('category', params.category);
        if (params.brand) qs.set('brand', params.brand);
        if (params.min_price !== null && params.min_price !== undefined && params.min_price !== '') {
          qs.set('min_price', String(params.min_price));
        }
        if (params.max_price !== null && params.max_price !== undefined && params.max_price !== '') {
          qs.set('max_price', String(params.max_price));
        }
        if (params.sort && params.sort !== 'default') {
          qs.set('sort', params.sort);
        }
      }
      var query = qs.toString();
      return requestJson('/api/products' + (query ? '?' + query : ''));
    },

    getProduct: function (id) {
      return requestJson('/api/products/' + encodeURIComponent(String(id)));
    },

    createProduct: function (payload) {
      return requestJson('/api/products', { method: 'POST', body: payload });
    },

    updateProduct: function (id, payload) {
      return requestJson('/api/products/' + encodeURIComponent(String(id)), {
        method: 'PUT',
        body: payload
      });
    },

    deleteProduct: function (id) {
      return requestJson('/api/products/' + encodeURIComponent(String(id)), {
        method: 'DELETE'
      });
    },

    getBrands: function (category) {
      var qs = new URLSearchParams();
      if (category && category !== 'all') qs.set('category', category);
      var query = qs.toString();
      return requestJson('/api/products/brands' + (query ? '?' + query : ''));
    },

    suggestProducts: function (q) {
      var qs = new URLSearchParams({ q: String(q || '') });
      return requestJson('/api/products/suggest?' + qs.toString());
    },

    recommendQuery: function (params) {
      var qs = new URLSearchParams();
      if (params) {
        if (params.q) qs.set('q', params.q);
        if (params.category && params.category !== 'all') qs.set('category', params.category);
        if (params.budget !== null && params.budget !== undefined && params.budget !== '') {
          qs.set('budget', String(params.budget));
        }
      }
      var query = qs.toString();
      return requestJson('/api/products/recommend-query' + (query ? '?' + query : ''));
    },

    getWishlist: function () {
      return requestJson('/api/wishlist');
    },

    addToWishlist: function (productId) {
      return requestJson('/api/wishlist', {
        method: 'POST',
        body: { product_id: Number(productId) }
      });
    },

    removeFromWishlist: function (productId) {
      return requestJson('/api/wishlist/' + encodeURIComponent(String(productId)), {
        method: 'DELETE'
      });
    },

    getDashboard: function () {
      return requestJson('/api/dashboard');
    },

    compare: function (payload) {
      return requestJson('/api/compare', { method: 'POST', body: payload });
    },

    recommend: function (payload) {
      return requestJson('/api/recommend', { method: 'POST', body: payload });
    },

    chat: function (message, context) {
      return requestJson('/api/chat', {
        method: 'POST',
        body: { message: message, context: context || {} }
      });
    },

    getHistory: function () {
      return requestJson('/api/history');
    },

    clearHistory: function () {
      return requestJson('/api/history', { method: 'DELETE' });
    }
  };

  global.SmartCartAPI = SmartCartAPI;
})(window);
