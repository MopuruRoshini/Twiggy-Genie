import {
  Address,
  Cart,
  ChatMessage,
  ConversationSummary,
  Dish,
  Order,
  OrderApprovalResponse,
  OrderPreview,
  PlatformStats,
  Restaurant,
  User,
} from '../types';

const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');
export const TOKEN_KEY = 'twiggy_genie_token';

export class ApiError extends Error {
  status: number;
  code: string;
  details: any;

  constructor(status: number, code: string, message: string, details?: any) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const text = await res.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { message: text };
  }

  if (!res.ok) {
    const detail = data?.detail;
    if (detail && typeof detail === 'object') {
      throw new ApiError(res.status, detail.code || 'API_ERROR', detail.message || 'Request failed', detail);
    }
    throw new ApiError(res.status, 'API_ERROR', typeof detail === 'string' ? detail : data?.message || `HTTP ${res.status}`);
  }
  return data as T;
}

export const api = {
  // Public stats & catalogue
  getStats: () => request<PlatformStats>('/api/stats'),

  getRestaurants: (params: Record<string, any> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== 'all') qs.set(k, String(v));
    });
    return request<{ total: number; restaurants: Restaurant[] }>(`/api/restaurants?${qs.toString()}`);
  },

  getRestaurant: (id: string) => request<Restaurant>(`/api/restaurants/${encodeURIComponent(id)}`),

  getMenu: (id: string, params: Record<string, any> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
    });
    return request<{ restaurant: Restaurant; categories: Record<string, Dish[]>; dishes: Dish[]; total_dishes: number }>(
      `/api/restaurants/${encodeURIComponent(id)}/menu?${qs.toString()}`
    );
  },

  getDishes: (params: Record<string, any> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== 'all') qs.set(k, String(v));
    });
    return request<{ total: number; dishes: Dish[] }>(`/api/dishes?${qs.toString()}`);
  },

  getDish: (id: string) => request<Dish>(`/api/dishes/${encodeURIComponent(id)}`),

  toggleFavorite: (restaurantId: string) =>
    request<{ restaurant_id: string; is_favorite: boolean }>(`/api/favorites/${encodeURIComponent(restaurantId)}`, {
      method: 'POST',
    }),

  // Auth & User
  signup: (payload: {
    email: string;
    password: string;
    full_name: string;
    city: string;
    diet: string;
    allergens: string[];
    default_budget?: number | null;
  }) => request<{ token: string; user: User }>('/api/auth/signup', { method: 'POST', body: JSON.stringify(payload) }),

  login: (email: string, password: string) =>
    request<{ token: string; user: User }>('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),

  forgotPassword: (email: string) =>
    request<{ message: string; expires_in_seconds: number; resend_cooldown_seconds: number }>(
      '/api/auth/forgot-password',
      { method: 'POST', body: JSON.stringify({ email }) }
    ),

  verifyResetOtp: (email: string, otp: string) =>
    request<{ verified: boolean; reset_token: string; expires_in_seconds: number; message: string }>(
      '/api/auth/verify-reset-otp',
      { method: 'POST', body: JSON.stringify({ email, otp }) }
    ),

  resetPassword: (payload: { reset_token: string; new_password: string; confirm_password: string }) =>
    request<{ message: string }>('/api/auth/reset-password', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  me: () => request<User>('/api/auth/me'),

  updateProfile: (payload: Record<string, any>) =>
    request<User>('/api/auth/profile', { method: 'PUT', body: JSON.stringify(payload) }),

  updatePreferences: (payload: Record<string, any>) =>
    request<User>('/api/auth/preferences', { method: 'PUT', body: JSON.stringify(payload) }),

  addAddress: (payload: Partial<Address>) =>
    request<Address>('/api/auth/addresses', { method: 'POST', body: JSON.stringify(payload) }),

  setDefaultAddress: (id: string) =>
    request<Address>(`/api/auth/addresses/${encodeURIComponent(id)}/default`, { method: 'PUT' }),

  deleteAddress: (id: string) =>
    request<{ deleted: boolean }>(`/api/auth/addresses/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  // Exact eval token endpoint
  createEvalToken: (payload: { diet: string; allergens: string[]; city: string; budget?: number }) =>
    request<{ token: string }>('/api/eval/token', { method: 'POST', body: JSON.stringify(payload) }),

  // Cart
  getCart: (addressId?: string) =>
    request<Cart>(addressId ? `/api/cart?address_id=${encodeURIComponent(addressId)}` : '/api/cart'),

  addToCart: (dishId: string, quantity = 1, replaceRestaurant = false) =>
    request<Cart>(`/api/cart/items?replace_restaurant=${replaceRestaurant}`, {
      method: 'POST',
      body: JSON.stringify({ dish_id: dishId, quantity }),
    }),

  updateCartItem: (dishId: string, quantity: number) =>
    request<Cart>(`/api/cart/items/${encodeURIComponent(dishId)}`, {
      method: 'PUT',
      body: JSON.stringify({ quantity }),
    }),

  removeCartItem: (dishId: string) =>
    request<Cart>(`/api/cart/items/${encodeURIComponent(dishId)}`, { method: 'DELETE' }),

  clearCart: () => request<Cart>('/api/cart', { method: 'DELETE' }),

  // Orders
  previewOrder: (addressId?: string, notes?: string) =>
    request<OrderPreview>('/api/orders/preview', {
      method: 'POST',
      body: JSON.stringify({ address_id: addressId || null, notes: notes || null }),
    }),

  approveOrder: (confirmationId: string, highValueApproved = false) =>
    request<OrderApprovalResponse>(`/api/orders/${encodeURIComponent(confirmationId)}/approve`, {
      method: 'POST',
      body: JSON.stringify({ high_value_approved: highValueApproved }),
    }),

  placeOrder: (confirmationId: string, highValueConfirm = false, notes?: string) =>
    request<Order>('/api/orders', {
      method: 'POST',
      body: JSON.stringify({ confirmation_id: confirmationId, high_value_confirm: highValueConfirm, notes: notes || null }),
    }),

  listOrders: () => request<{ orders: Order[] }>('/api/orders'),

  trackOrder: (orderId: string) => request<Order>(`/api/orders/${encodeURIComponent(orderId)}/track`),

  cancelOrder: (orderId: string, reason?: string) =>
    request<Order>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason: reason || 'Cancelled by customer' }),
    }),

  // Agent
  agentStatus: () => request<{ configured: boolean; model: string; mcp_endpoint: string }>('/api/agent/status'),

  listConversations: () => request<{ conversations: ConversationSummary[] }>('/api/agent/conversations'),

  getConversation: (id: string) =>
    request<{ id: string; title: string; messages: ChatMessage[] }>(`/api/agent/conversations/${encodeURIComponent(id)}`),

  deleteConversation: (id: string) =>
    request<{ deleted: boolean }>(`/api/agent/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  async streamAgentChat(
    message: string,
    conversationId: string | null,
    onEvent: (eventName: string, data: any) => void,
    timeoutMs = 90000
  ) {
    const token = getStoredToken();
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);

    try {
      const res = await fetch(`${API_BASE}/api/agent/chat/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ message, conversation_id: conversationId }),
        signal: controller.signal,
      });

      if (!res.ok) {
        let msg = `HTTP ${res.status}`;
        let code = 'STREAM_ERROR';
        try {
          const errJson = await res.json();
          const detail = errJson?.detail;
          if (detail && typeof detail === 'object') {
            code = detail.code || code;
            msg = detail.message || msg;
          } else if (typeof detail === 'string') {
            msg = detail;
          } else if (errJson?.message) {
            msg = errJson.message;
          }
        } catch {
          const errText = await res.text().catch(() => '');
          if (errText) msg = errText;
        }
        throw new ApiError(res.status, code, msg);
      }

      const reader = res.body?.getReader();
      if (!reader) throw new ApiError(500, 'NO_STREAM', 'Streaming response unavailable.');

      const decoder = new TextDecoder();
      let buffer = '';

      const dispatchBlock = (block: string) => {
        const lines = block.split('\n');
        let evtName = 'message';
        const dataLines: string[] = [];
        for (const line of lines) {
          if (line.startsWith('event:')) {
            evtName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trimStart());
          }
        }
        if (dataLines.length === 0) return;
        const dataStr = dataLines.join('\n');
        try {
          onEvent(evtName, JSON.parse(dataStr));
        } catch {
          onEvent(evtName, dataStr);
        }
      };

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
        const blocks = buffer.split('\n\n');
        buffer = blocks.pop() || '';
        for (const block of blocks) {
          if (block.trim()) dispatchBlock(block);
        }
      }
      if (buffer.trim()) dispatchBlock(buffer);
    } catch (err: any) {
      if (err?.name === 'AbortError') {
        throw new ApiError(408, 'REQUEST_TIMEOUT', "Genie took too long to respond. Please try again.");
      }
      if (err instanceof ApiError) throw err;
      throw new ApiError(0, 'NETWORK_ERROR', 'Unable to connect to the Twiggy Genie backend. Please check that the server is running.');
    } finally {
      window.clearTimeout(timeoutId);
    }
  },
};
