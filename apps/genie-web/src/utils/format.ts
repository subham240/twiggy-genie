import type { DietaryPreference, OrderStatus } from '../types/api';

export const CITIES = [
  'Bengaluru',
  'Chennai',
  'Delhi',
  'Hyderabad',
  'Mumbai',
  'Pune',
] as const;

export const CUISINES = [
  'Biryani',
  'Chinese',
  'Desserts',
  'Healthy',
  'North Indian',
  'Seafood',
  'South Indian',
  'Street Food',
] as const;

export const CANONICAL_ALLERGENS: { code: string; label: string }[] = [
  { code: 'dairy', label: 'Dairy' },
  { code: 'egg', label: 'Egg' },
  { code: 'gluten', label: 'Gluten' },
  { code: 'peanut', label: 'Peanut' },
  { code: 'shellfish', label: 'Shellfish' },
  { code: 'soy', label: 'Soy' },
  { code: 'tree_nut', label: 'Tree Nut' },
];

export const DIET_OPTIONS: { value: DietaryPreference; label: string; hint: string }[] = [
  { value: 'veg', label: 'Vegetarian', hint: 'Plant-based & dairy only' },
  { value: 'jain', label: 'Jain', hint: 'Verified Jain-friendly dishes' },
  { value: 'eggetarian', label: 'Eggetarian', hint: 'Vegetarian plus egg dishes' },
  { value: 'nonveg', label: 'Non-Vegetarian', hint: 'All dietary categories' },
];

export const ORDER_LIFECYCLE: OrderStatus[] = [
  'PLACED',
  'ACCEPTED',
  'PREPARING',
  'OUT_FOR_DELIVERY',
  'DELIVERED',
];

export function formatINR(amount: number): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(amount);
}

export function formatRating(rating: number | string): string {
  const num = typeof rating === 'string' ? parseFloat(rating) : rating;
  return Number.isFinite(num) ? num.toFixed(1) : '—';
}

export function formatPriceBand(band: number): string {
  const clamped = Math.max(1, Math.min(4, Math.round(band || 1)));
  return '₹'.repeat(clamped);
}

export function formatRelativeDate(iso: string): string {
  try {
    const d = new Date(iso);
    return new Intl.DateTimeFormat('en-IN', {
      day: 'numeric',
      month: 'short',
      hour: 'numeric',
      minute: '2-digit',
    }).format(d);
  } catch {
    return iso;
  }
}

export function cuisineImage(cuisine: string): string {
  const key = (cuisine || '').toLowerCase();
  if (key.includes('biryani')) return '/images/cuisine-biryani.jpg';
  if (key.includes('south')) return '/images/cuisine-south-indian.jpg';
  if (key.includes('north')) return '/images/cuisine-north-indian.jpg';
  if (key.includes('chinese')) return '/images/cuisine-chinese.jpg';
  if (key.includes('dessert')) return '/images/cuisine-desserts.jpg';
  if (key.includes('sea')) return '/images/cuisine-seafood.jpg';
  if (key.includes('street')) return '/images/cuisine-street-food.jpg';
  if (key.includes('healthy')) return '/images/cuisine-healthy.jpg';
  return '/images/hero-feast.jpg';
}

export function spiceLabel(level: number | null): string {
  if (level === null || level === undefined) return 'Unknown spice';
  if (level === 0) return 'No spice';
  if (level <= 1) return 'Mild';
  if (level === 2) return 'Medium-mild';
  if (level === 3) return 'Medium';
  if (level === 4) return 'Spicy';
  return 'Fiery';
}

export function toolHumanLabel(toolName: string): string {
  const map: Record<string, string> = {
    search_restaurants: 'Searching restaurants',
    get_menu: 'Reading restaurant menu',
    add_to_cart: 'Adding item to cart',
    view_cart: 'Syncing active cart',
    preview_order: 'Preparing order preview',
    place_order: 'Confirming & placing order',
    track_order: 'Checking order status',
    cancel_order: 'Cancelling order',
  };
  return map[toolName] || toolName;
}

export function summarizeToolPayload(toolName: string, result: Record<string, unknown>, isError: boolean): string {
  if (isError) {
    const err = result.error as { message?: string } | undefined;
    return err?.message || (typeof result.detail === 'string' ? result.detail : 'Request blocked or failed.');
  }
  if (toolName === 'search_restaurants') {
    const items = Array.isArray(result.items) ? result.items : [];
    const total = (result.pagination as { total?: number } | undefined)?.total ?? items.length;
    return `Found ${total} matching restaurant${total === 1 ? '' : 's'}.`;
  }
  if (toolName === 'get_menu') {
    const name = typeof result.restaurant_name === 'string' ? result.restaurant_name : 'menu';
    const items = Array.isArray(result.items) ? result.items : [];
    return `Loaded ${items.length} dish${items.length === 1 ? '' : 'es'} from ${name}.`;
  }
  if (toolName === 'add_to_cart' || toolName === 'view_cart') {
    const items = Array.isArray(result.items) ? result.items : [];
    const total = typeof result.total_inr === 'number' ? formatINR(result.total_inr) : '';
    return `${items.length} line item${items.length === 1 ? '' : 's'}${total ? ` · Total ${total}` : ''}`;
  }
  if (toolName === 'preview_order') {
    const total = typeof result.total_inr === 'number' ? formatINR(result.total_inr) : '';
    return total ? `Preview ready · Total ${total} (awaiting confirmation)` : 'Preview ready.';
  }
  if (toolName === 'place_order') {
    const num = typeof result.order_number === 'string' ? result.order_number : '';
    return num ? `Order ${num} placed.` : 'Order placed.';
  }
  if (toolName === 'track_order' || toolName === 'cancel_order') {
    const status = typeof result.status === 'string' ? result.status.replace(/_/g, ' ') : '';
    return status ? `Status: ${status}` : 'Updated.';
  }
  return 'Completed.';
}

export function orderStatusLabel(status: OrderStatus): string {
  const labels: Record<OrderStatus, string> = {
    PLACED: 'Placed',
    ACCEPTED: 'Accepted',
    PREPARING: 'Preparing',
    OUT_FOR_DELIVERY: 'Out for Delivery',
    DELIVERED: 'Delivered',
    CANCELLED: 'Cancelled',
  };
  return labels[status] || status;
}

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(' ');
}
