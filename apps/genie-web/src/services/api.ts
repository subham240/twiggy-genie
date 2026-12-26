import type {
  AddressPayload,
  AddressResponse,
  CartResponse,
  ChatResponse,
  ConversationDetailResponse,
  ConversationSummaryResponse,
  DietaryPreference,
  DishListResponse,
  GroupOrderDetailDTO,
  GroupOrderMergeResult,
  GroupOrderSummaryDTO,
  InferenceStatusResponse,
  MenuResponse,
  OrderDetailResponse,
  OrderPreviewResponse,
  OrderSummaryResponse,
  OrderTrackingResponse,
  PaginatedResponse,
  RestaurantDetail,
  RestaurantSummary,
  SuggestionsResponse,
  TokenResponse,
  UserAllergensResponse,
  UserProfileResponse,
  UserPublic,
} from '../types/api';

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
const TOKEN_STORAGE_KEY = 'tg_access_token';

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

let onUnauthorizedCallback: (() => void) | null = null;

export function setUnauthorizedHandler(cb: (() => void) | null): void {
  onUnauthorizedCallback = cb;
}

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage errors (private browsing, etc.)
  }
}

function buildUrl(path: string, params?: Record<string, string | number | boolean | string[] | null | undefined>): string {
  const url = `${BASE_URL}${path}`;
  if (!params) return url;
  const search = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v === undefined || v === null || v === '') return;
    if (Array.isArray(v)) {
      v.forEach((item) => {
        if (item) search.append(k, item);
      });
    } else {
      search.append(k, String(v));
    }
  });
  const qs = search.toString();
  return qs ? `${url}?${qs}` : url;
}

function extractErrorMessage(body: unknown, status: number): { message: string; code?: string } {
  if (body && typeof body === 'object') {
    const obj = body as Record<string, unknown>;
    if (obj.error && typeof obj.error === 'object') {
      const err = obj.error as { message?: string; code?: string };
      return {
        message: err.message || `Request failed (${status})`,
        code: err.code,
      };
    }
    if (typeof obj.detail === 'string') {
      return { message: obj.detail };
    }
    if (Array.isArray(obj.detail) && obj.detail.length > 0) {
      const first = obj.detail[0] as { msg?: string; loc?: (string | number)[] };
      const field = first.loc ? String(first.loc[first.loc.length - 1]) : '';
      return {
        message: field && first.msg ? `${field}: ${first.msg}` : first.msg || 'Validation error.',
      };
    }
    if (typeof obj.message === 'string') {
      return { message: obj.message };
    }
  }
  if (status === 401) return { message: 'Your session expired. Please sign in again.' };
  if (status === 403) return { message: 'You do not have permission to perform that action.' };
  if (status === 404) return { message: 'Requested resource was not found.' };
  if (status === 429) return { message: 'Too many requests. Please wait a moment and retry.' };
  if (status === 503) return { message: 'Service temporarily unavailable. Please try again.' };
  if (status >= 500) return { message: 'Something went wrong on the server. Please try again.' };
  return { message: `Request failed (HTTP ${status}).` };
}

async function request<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    params?: Record<string, string | number | boolean | string[] | null | undefined>;
    auth?: boolean;
    signal?: AbortSignal;
  } = {}
): Promise<T> {
  const { method = 'GET', body, params, auth = true, signal } = options;
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const token = auth ? getStoredToken() : null;
  if (token) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(buildUrl(path, params), {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError(
      'Unable to reach the Twiggy Genie API. Verify the backend server is running.',
      0,
      'NETWORK_ERROR'
    );
  }

  if (res.status === 204) return undefined as T;

  let parsed: unknown = null;
  const text = await res.text();
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = { detail: text.slice(0, 200) };
    }
  }

  if (!res.ok) {
    if (res.status === 401 && auth && token && onUnauthorizedCallback) {
      onUnauthorizedCallback();
    }
    const { message, code } = extractErrorMessage(parsed, res.status);
    throw new ApiError(message, res.status, code);
  }

  return parsed as T;
}

export type StreamEventHandler = {
  onStatus?: (data: { conversation_id: string; provider: string; model: string; environment: string }) => void;
  onTextDelta?: (data: { text: string }) => void;
  onToolCall?: (data: { tool_name: string; arguments: Record<string, unknown> }) => void;
  onToolResult?: (data: { tool_name: string; is_error: boolean; error_code: string | null; result: Record<string, unknown> }) => void;
  onWarning?: (data: { warnings: string[] }) => void;
  onError?: (data: { code?: string; message: string; retryable?: boolean }) => void;
  onDone?: (data: ChatResponse) => void;
};

export const api = {
  // Health & status
  health: () => request<{ status: string; version: string }>('/health', { auth: false }),
  agentStatus: (signal?: AbortSignal) =>
    request<InferenceStatusResponse>('/api/agent/status', { auth: false, signal }),

  // Auth
  register: (payload: { full_name: string; email: string; password: string }) =>
    request<UserPublic>('/api/auth/register', { method: 'POST', body: payload, auth: false }),
  login: (payload: { email: string; password: string }) =>
    request<TokenResponse>('/api/auth/login', { method: 'POST', body: payload, auth: false }),
  me: (signal?: AbortSignal) => request<UserPublic>('/api/auth/me', { signal }),

  // Profile, Allergens & Addresses
  getProfile: (signal?: AbortSignal) => request<UserProfileResponse>('/api/users/me/profile', { signal }),
  updateProfile: (payload: {
    dietary_preference: DietaryPreference;
    default_budget_inr: number | null;
    city: string | null;
  }) => request<UserProfileResponse>('/api/users/me/profile', { method: 'PUT', body: payload }),
  getAllergens: (signal?: AbortSignal) => request<UserAllergensResponse>('/api/users/me/allergens', { signal }),
  updateAllergens: (allergens: string[]) =>
    request<UserAllergensResponse>('/api/users/me/allergens', { method: 'PUT', body: { allergens } }),
  listAddresses: (signal?: AbortSignal) => request<AddressResponse[]>('/api/users/me/addresses', { signal }),
  createAddress: (payload: AddressPayload) =>
    request<AddressResponse>('/api/users/me/addresses', { method: 'POST', body: payload }),
  updateAddress: (id: string, payload: AddressPayload) =>
    request<AddressResponse>(`/api/users/me/addresses/${id}`, { method: 'PUT', body: payload }),
  deleteAddress: (id: string) =>
    request<void>(`/api/users/me/addresses/${id}`, { method: 'DELETE' }),
  setDefaultAddress: (id: string) =>
    request<AddressResponse>(`/api/users/me/addresses/${id}/default`, { method: 'PATCH' }),

  // Catalog
  listRestaurants: (
    params: {
      city?: string;
      cuisine?: string;
      min_rating?: number;
      is_open?: boolean;
      page?: number;
      page_size?: number;
    } = {},
    signal?: AbortSignal
  ) =>
    request<PaginatedResponse<RestaurantSummary>>('/api/restaurants', {
      params,
      auth: false,
      signal,
    }),
  getRestaurant: (id: string, signal?: AbortSignal) =>
    request<RestaurantDetail>(`/api/restaurants/${encodeURIComponent(id)}`, { auth: false, signal }),
  getMenu: (
    id: string,
    params: { page?: number; page_size?: number; lat?: number; lng?: number } = {},
    signal?: AbortSignal
  ) =>
    request<MenuResponse>(`/api/restaurants/${encodeURIComponent(id)}/menu`, {
      params,
      auth: false,
      signal,
    }),
  listDishes: (
    params: {
      restaurant_id?: string;
      city?: string;
      cuisine?: string;
      dietary?: string;
      is_vegetarian?: boolean;
      jain_friendly?: boolean;
      max_price?: number;
      spice_level?: number;
      min_spice?: number;
      max_spice?: number;
      exclude_allergens?: string[];
      only_open_restaurants?: boolean;
      lat?: number;
      lng?: number;
      page?: number;
      page_size?: number;
    } = {},
    signal?: AbortSignal
  ) =>
    request<DishListResponse>('/api/dishes', {
      params,
      auth: false,
      signal,
    }),

  // Cart
  getCart: (signal?: AbortSignal) => request<CartResponse>('/api/cart', { signal }),
  addToCart: (dish_id: string, quantity: number) =>
    request<CartResponse>('/api/cart/items', { method: 'POST', body: { dish_id, quantity } }),
  updateCartItem: (itemId: string, quantity: number) =>
    request<CartResponse>(`/api/cart/items/${itemId}`, { method: 'PATCH', body: { quantity } }),
  removeCartItem: (itemId: string) =>
    request<CartResponse>(`/api/cart/items/${itemId}`, { method: 'DELETE' }),
  clearCart: () => request<CartResponse>('/api/cart', { method: 'DELETE' }),

  // Orders
  previewOrder: (address_id?: string) =>
    request<OrderPreviewResponse>('/api/orders/preview', {
      method: 'POST',
      body: address_id ? { address_id } : {},
    }),
  placeOrder: (confirmation_id: string, high_value_confirmed = false) =>
    request<OrderDetailResponse>('/api/orders/place', {
      method: 'POST',
      body: { confirmation_id, high_value_confirmed },
    }),
  listOrders: (signal?: AbortSignal) => request<OrderSummaryResponse[]>('/api/orders', { signal }),
  getOrder: (orderId: string, signal?: AbortSignal) =>
    request<OrderDetailResponse>(`/api/orders/${encodeURIComponent(orderId)}`, { signal }),
  trackOrder: (orderId: string, signal?: AbortSignal) =>
    request<OrderTrackingResponse>(`/api/orders/${encodeURIComponent(orderId)}/track`, { signal }),
  advanceOrder: (orderId: string) =>
    request<OrderDetailResponse>(`/api/orders/${encodeURIComponent(orderId)}/advance`, {
      method: 'POST',
    }),
  cancelOrder: (orderId: string, reason?: string) =>
    request<OrderDetailResponse>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: 'POST',
      body: reason ? { reason } : {},
    }),

  // Agent Conversations
  listConversations: (signal?: AbortSignal) =>
    request<ConversationSummaryResponse[]>('/api/agent/conversations', { signal }),
  createConversation: (title = 'New conversation') =>
    request<ConversationSummaryResponse>('/api/agent/conversations', {
      method: 'POST',
      body: { title },
    }),
  getConversation: (id: string, signal?: AbortSignal) =>
    request<ConversationDetailResponse>(`/api/agent/conversations/${id}`, { signal }),
  deleteConversation: (id: string) =>
    request<void>(`/api/agent/conversations/${id}`, { method: 'DELETE' }),

  // Real SSE Streaming Chat
  async streamChat(
    payload: { message: string; conversation_id?: string | null },
    handlers: StreamEventHandler,
    signal?: AbortSignal
  ): Promise<void> {
    const token = getStoredToken();
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    };
    if (token) headers.Authorization = `Bearer ${token}`;

    const res = await fetch(buildUrl('/api/agent/chat/stream'), {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
      signal,
    });

    if (!res.ok) {
      if (res.status === 401 && token && onUnauthorizedCallback) onUnauthorizedCallback();
      const text = await res.text();
      let parsed: unknown = null;
      try {
        parsed = JSON.parse(text);
      } catch {
        parsed = { detail: text };
      }
      const { message, code } = extractErrorMessage(parsed, res.status);
      throw new ApiError(message, res.status, code);
    }

    if (!res.body) {
      throw new ApiError('Streaming response body unavailable.', 500, 'STREAM_UNAVAILABLE');
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    const dispatch = (rawEvent: string) => {
      const lines = rawEvent.split(/\r?\n/);
      let eventName = 'message';
      const dataLines: string[] = [];
      for (const ln of lines) {
        if (ln.startsWith('event:')) eventName = ln.slice(6).trim();
        else if (ln.startsWith('data:')) dataLines.push(ln.slice(5).trim());
      }
      if (dataLines.length === 0) return;
      let data: unknown;
      try {
        data = JSON.parse(dataLines.join('\n'));
      } catch {
        return;
      }
      if (eventName === 'status') handlers.onStatus?.(data as Parameters<NonNullable<StreamEventHandler['onStatus']>>[0]);
      else if (eventName === 'text_delta') handlers.onTextDelta?.(data as Parameters<NonNullable<StreamEventHandler['onTextDelta']>>[0]);
      else if (eventName === 'tool_call') handlers.onToolCall?.(data as Parameters<NonNullable<StreamEventHandler['onToolCall']>>[0]);
      else if (eventName === 'tool_result') handlers.onToolResult?.(data as Parameters<NonNullable<StreamEventHandler['onToolResult']>>[0]);
      else if (eventName === 'warning') handlers.onWarning?.(data as Parameters<NonNullable<StreamEventHandler['onWarning']>>[0]);
      else if (eventName === 'error') handlers.onError?.(data as Parameters<NonNullable<StreamEventHandler['onError']>>[0]);
      else if (eventName === 'done') handlers.onDone?.(data as ChatResponse);
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split(/\r?\n\r?\n/);
      buffer = parts.pop() || '';
      for (const part of parts) {
        if (part.trim()) dispatch(part);
      }
    }
    if (buffer.trim()) dispatch(buffer);
  },

  // Bonus: Time-of-day & weather suggestions
  getSuggestions: (city: string, diet?: string, signal?: AbortSignal) =>
    request<SuggestionsResponse>('/api/suggestions', {
      params: { city, diet, limit: 8 },
      signal,
    }),

  // Bonus: Shared Group Orders
  createGroupOrder: (payload: { title: string; restaurant_id?: string | null }) =>
    request<GroupOrderDetailDTO>('/api/group-orders', {
      method: 'POST',
      body: { title: payload.title, ...(payload.restaurant_id ? { restaurant_id: payload.restaurant_id } : {}) },
    }),
  listGroupOrders: (signal?: AbortSignal) =>
    request<GroupOrderSummaryDTO[]>('/api/group-orders', { signal }),
  getGroupOrder: (shareCode: string, signal?: AbortSignal) =>
    request<GroupOrderDetailDTO>(`/api/group-orders/${encodeURIComponent(shareCode)}`, { signal }),
  addGroupOrderItem: (
    shareCode: string,
    payload: { participant_name: string; dish_id: string; quantity?: number }
  ) =>
    request<GroupOrderDetailDTO>(`/api/group-orders/${encodeURIComponent(shareCode)}/items`, {
      method: 'POST',
      body: { participant_name: payload.participant_name, dish_id: payload.dish_id, quantity: payload.quantity ?? 1 },
    }),
  removeGroupOrderItem: (shareCode: string, itemId: string) =>
    request<GroupOrderDetailDTO>(
      `/api/group-orders/${encodeURIComponent(shareCode)}/items/${encodeURIComponent(itemId)}`,
      { method: 'DELETE' }
    ),
  closeGroupOrder: (shareCode: string) =>
    request<GroupOrderDetailDTO>(`/api/group-orders/${encodeURIComponent(shareCode)}/close`, {
      method: 'POST',
    }),
  mergeGroupOrderToCart: (shareCode: string) =>
    request<GroupOrderMergeResult>(
      `/api/group-orders/${encodeURIComponent(shareCode)}/merge-to-cart`,
      { method: 'POST' }
    ),
};
