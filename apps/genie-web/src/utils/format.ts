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

const DISH_IMAGE_BY_BASE: Record<string, string> = {
  'egg biryani': '/images/dishes/egg-biryani.jpg',
  'hyderabadi chicken biryani': '/images/dishes/hyderabadi-chicken-biryani.jpg',
  'mutton biryani': '/images/dishes/mutton-biryani.jpg',
  'paneer biryani': '/images/dishes/paneer-biryani.jpg',
  'veg dum biryani': '/images/dishes/veg-dum-biryani.jpg',
  'chilli paneer': '/images/dishes/chilli-paneer.jpg',
  'egg fried rice': '/images/dishes/egg-fried-rice.jpg',
  'kung pao chicken': '/images/dishes/kung-pao-chicken.jpg',
  'schezwan fried rice': '/images/dishes/schezwan-fried-rice.jpg',
  'veg hakka noodles': '/images/dishes/veg-hakka-noodles.jpg',
  'veg manchurian': '/images/dishes/veg-manchurian.jpg',
  'chocolate brownie': '/images/dishes/chocolate-brownie.jpg',
  'fruit custard': '/images/dishes/fruit-custard.jpg',
  'gulab jamun': '/images/dishes/gulab-jamun.jpg',
  'peanut chikki': '/images/dishes/peanut-chikki.jpg',
  'rasmalai': '/images/dishes/rasmalai.jpg',
  'grilled chicken bowl': '/images/dishes/grilled-chicken-bowl.jpg',
  'millet khichdi': '/images/dishes/millet-khichdi.jpg',
  'paneer tikka salad': '/images/dishes/paneer-tikka-salad.jpg',
  'quinoa salad': '/images/dishes/quinoa-salad.jpg',
  'sprouts chaat': '/images/dishes/sprouts-chaat.jpg',
  'aloo paratha': '/images/dishes/aloo-paratha.jpg',
  'butter chicken': '/images/dishes/butter-chicken.jpg',
  'chole bhature': '/images/dishes/chole-bhature.jpg',
  'dal makhani': '/images/dishes/dal-makhani.jpg',
  'jeera rice': '/images/dishes/jeera-rice.jpg',
  'kadai paneer': '/images/dishes/kadai-paneer.jpg',
  'paneer butter masala': '/images/dishes/paneer-butter-masala.jpg',
  'rogan josh': '/images/dishes/rogan-josh.jpg',
  'crab masala': '/images/dishes/crab-masala.jpg',
  'fish fry': '/images/dishes/fish-fry.jpg',
  'prawn curry': '/images/dishes/prawn-curry.jpg',
  'veg thali (coastal)': '/images/dishes/veg-thali-coastal.jpg',
  'chettinad chicken': '/images/dishes/chettinad-chicken.jpg',
  'idli sambar': '/images/dishes/idli-sambar.jpg',
  'lemon rice': '/images/dishes/lemon-rice.jpg',
  'masala dosa': '/images/dishes/masala-dosa.jpg',
  'medu vada': '/images/dishes/medu-vada.jpg',
  'mysore masala dosa': '/images/dishes/mysore-masala-dosa.jpg',
  'rava upma': '/images/dishes/rava-upma.jpg',
  'bhel puri': '/images/dishes/bhel-puri.jpg',
  'chicken kathi roll': '/images/dishes/chicken-kathi-roll.jpg',
  'dabeli': '/images/dishes/dabeli.jpg',
  'pani puri': '/images/dishes/pani-puri.jpg',
  'pav bhaji': '/images/dishes/pav-bhaji.jpg',
  'vada pav': '/images/dishes/vada-pav.jpg',
};

const CUISINE_IMAGE_POOLS: Record<string, string[]> = {
  biryani: [
    '/images/cuisine-biryani.jpg',
    '/images/dishes/hyderabadi-chicken-biryani.jpg',
    '/images/dishes/mutton-biryani.jpg',
    '/images/dishes/egg-biryani.jpg',
    '/images/dishes/paneer-biryani.jpg',
    '/images/dishes/veg-dum-biryani.jpg',
  ],
  chinese: [
    '/images/cuisine-chinese.jpg',
    '/images/dishes/veg-hakka-noodles.jpg',
    '/images/dishes/veg-manchurian.jpg',
    '/images/dishes/chilli-paneer.jpg',
    '/images/dishes/kung-pao-chicken.jpg',
    '/images/dishes/schezwan-fried-rice.jpg',
    '/images/dishes/egg-fried-rice.jpg',
  ],
  desserts: [
    '/images/cuisine-desserts.jpg',
    '/images/dishes/gulab-jamun.jpg',
    '/images/dishes/rasmalai.jpg',
    '/images/dishes/chocolate-brownie.jpg',
    '/images/dishes/fruit-custard.jpg',
    '/images/dishes/peanut-chikki.jpg',
  ],
  healthy: [
    '/images/cuisine-healthy.jpg',
    '/images/dishes/paneer-tikka-salad.jpg',
    '/images/dishes/sprouts-chaat.jpg',
    '/images/dishes/quinoa-salad.jpg',
    '/images/dishes/grilled-chicken-bowl.jpg',
    '/images/dishes/millet-khichdi.jpg',
  ],
  'north indian': [
    '/images/cuisine-north-indian.jpg',
    '/images/dishes/butter-chicken.jpg',
    '/images/dishes/paneer-butter-masala.jpg',
    '/images/dishes/chole-bhature.jpg',
    '/images/dishes/dal-makhani.jpg',
    '/images/dishes/aloo-paratha.jpg',
    '/images/dishes/kadai-paneer.jpg',
    '/images/dishes/rogan-josh.jpg',
  ],
  seafood: [
    '/images/cuisine-seafood.jpg',
    '/images/dishes/fish-fry.jpg',
    '/images/dishes/prawn-curry.jpg',
    '/images/dishes/crab-masala.jpg',
    '/images/dishes/veg-thali-coastal.jpg',
  ],
  'south indian': [
    '/images/cuisine-south-indian.jpg',
    '/images/dishes/mysore-masala-dosa.jpg',
    '/images/dishes/masala-dosa.jpg',
    '/images/dishes/idli-sambar.jpg',
    '/images/dishes/medu-vada.jpg',
    '/images/dishes/lemon-rice.jpg',
    '/images/dishes/rava-upma.jpg',
    '/images/dishes/chettinad-chicken.jpg',
  ],
  'street food': [
    '/images/cuisine-street-food.jpg',
    '/images/dishes/pani-puri.jpg',
    '/images/dishes/vada-pav.jpg',
    '/images/dishes/pav-bhaji.jpg',
    '/images/dishes/bhel-puri.jpg',
    '/images/dishes/dabeli.jpg',
    '/images/dishes/chicken-kathi-roll.jpg',
  ],
};

function stableHash(input: string): number {
  let h = 2166136261;
  for (let i = 0; i < input.length; i += 1) {
    h ^= input.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return Math.abs(h);
}

export function dishImage(dishName: string, cuisine: string): string {
  const base = (dishName || '')
    .replace(/\s*\((regular|large|combo|special)\)\s*$/i, '')
    .trim()
    .toLowerCase();
  if (DISH_IMAGE_BY_BASE[base]) return DISH_IMAGE_BY_BASE[base];
  for (const [key, url] of Object.entries(DISH_IMAGE_BY_BASE)) {
    if (base.includes(key)) return url;
  }
  return cuisineImage(cuisine);
}

export function restaurantImage(restaurantId: string, cuisine: string): string {
  const key = (cuisine || '').trim().toLowerCase();
  const pool = CUISINE_IMAGE_POOLS[key];
  if (!pool || pool.length === 0) return cuisineImage(cuisine);
  const idx = stableHash(`${restaurantId}:${key}`) % pool.length;
  return pool[idx];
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
