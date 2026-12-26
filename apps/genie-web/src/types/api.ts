export type DietaryPreference = 'veg' | 'nonveg' | 'jain' | 'eggetarian';

export type OrderStatus =
  | 'PLACED'
  | 'ACCEPTED'
  | 'PREPARING'
  | 'OUT_FOR_DELIVERY'
  | 'DELIVERED'
  | 'CANCELLED';

export interface PaginationMeta {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface PaginatedResponse<T> {
  items: T[];
  pagination: PaginationMeta;
}

export interface UserPublic {
  id: string;
  email: string;
  full_name: string;
  phone_number: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: 'bearer';
  expires_in: number;
}

export interface UserProfileResponse {
  id: string;
  dietary_preference: DietaryPreference;
  default_budget_inr: number | null;
  city: string | null;
  created_at: string;
  updated_at: string;
}

export interface AllergenItem {
  code: string;
  display_name: string;
}

export interface UserAllergensResponse {
  allergens: string[];
  details: AllergenItem[];
}

export interface AddressResponse {
  id: string;
  label: string;
  recipient_name: string;
  phone_number: string;
  address_line: string;
  city: string;
  state: string;
  postal_code: string;
  latitude: number | null;
  longitude: number | null;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface AddressPayload {
  label: string;
  recipient_name: string;
  phone_number: string;
  address_line: string;
  city: string;
  state: string;
  postal_code: string;
  latitude?: number | null;
  longitude?: number | null;
  is_default?: boolean;
}

export interface EtaEstimate {
  prep_minutes: number;
  distance_km: number | null;
  travel_minutes: number | null;
  buffer_minutes: number | null;
  eta_minutes: number | null;
  method: string;
}

export interface RestaurantSummary {
  id: string;
  name: string;
  city: string;
  address: string | null;
  cuisine: string;
  rating: string | number;
  open_hours: string | null;
  opening_time: string | null;
  closing_time: string | null;
  closes_next_day: boolean;
  is_open: boolean;
  price_band: number;
  lat: number | null;
  lng: number | null;
}

export interface RestaurantDetail extends RestaurantSummary {
  description: string;
  description_trust: string;
  data_trust_notice: string;
  created_at: string;
  updated_at: string;
}

export interface DishItem {
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_city: string;
  restaurant_is_open: boolean;
  name: string;
  description: string | null;
  price_inr: number;
  cuisine: string;
  veg_type: 'veg' | 'egg' | 'nonveg' | 'unknown' | string;
  is_vegetarian: boolean | null;
  jain_friendly: boolean | null;
  spice_level: number | null;
  allergens: string[];
  allergens_known: boolean;
  prep_minutes: number;
  rating: string | number;
  is_available: boolean;
  eta: EtaEstimate | null;
  created_at: string;
  updated_at: string;
}

export interface MenuResponse {
  restaurant_id: string;
  restaurant_name: string;
  restaurant_city: string;
  restaurant_is_open: boolean;
  open_hours: string | null;
  items: DishItem[];
  pagination: PaginationMeta;
  allergen_disclaimer: string;
}

export interface DishListResponse {
  items: DishItem[];
  pagination: PaginationMeta;
  allergen_disclaimer: string;
}

export interface BudgetStatus {
  default_budget_inr: number | null;
  total_inr: number;
  within_budget: boolean;
  budget_difference_inr: number | null;
  budget_warning: string | null;
  high_value_threshold_inr: number;
  requires_high_value_confirmation: boolean;
  high_value_warning: string | null;
}

export interface CartItemResponse {
  id: string;
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string;
  quantity: number;
  unit_price_inr: number;
  snapshot_unit_price_inr: number;
  price_changed: boolean;
  line_total_inr: number;
  veg_type: string;
  allergens: string[];
}

export interface CartResponse {
  cart_id: string;
  status: string;
  restaurant_id: string | null;
  restaurant_name: string | null;
  items: CartItemResponse[];
  subtotal_inr: number;
  delivery_fee_inr: number;
  delivery_fee_is_estimate: boolean;
  total_inr: number;
  budget: BudgetStatus;
  allergen_disclaimer: string;
}

export interface OrderAddressSnapshot {
  id: string | null;
  label: string;
  recipient_name: string;
  phone_number: string;
  address_line: string;
  city: string;
  state: string;
  postal_code: string;
  latitude: number | null;
  longitude: number | null;
}

export interface OrderPreviewItem {
  dish_id: string;
  dish_name: string;
  restaurant_name: string;
  quantity: number;
  unit_price_inr: number;
  line_total_inr: number;
}

export interface OrderPreviewResponse {
  confirmation_id: string;
  expires_at: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_is_open: boolean;
  items: OrderPreviewItem[];
  subtotal_inr: number;
  delivery_fee_inr: number;
  delivery_fee_is_estimate: boolean;
  total_inr: number;
  delivery_address: OrderAddressSnapshot;
  eta: EtaEstimate;
  budget: BudgetStatus;
  requires_high_value_confirmation: boolean;
  allergen_disclaimer: string;
}

export interface OrderItemResponse {
  dish_id: string;
  dish_name: string;
  restaurant_name: string;
  quantity: number;
  unit_price_inr: number;
  line_total_inr: number;
}

export interface OrderEventResponse {
  previous_status: OrderStatus | null;
  new_status: OrderStatus;
  event_description: string;
  created_at: string;
}

export interface OrderSummaryResponse {
  order_number: string;
  status: OrderStatus;
  restaurant_id: string;
  restaurant_name: string;
  item_count: number;
  total_inr: number;
  eta_minutes: number | null;
  is_cancellable: boolean;
  created_at: string;
  updated_at: string;
}

export interface OrderDetailResponse {
  order_number: string;
  status: OrderStatus;
  restaurant_id: string;
  restaurant_name: string;
  items: OrderItemResponse[];
  subtotal_inr: number;
  delivery_fee_inr: number;
  delivery_fee_is_estimate: boolean;
  total_inr: number;
  delivery_address: OrderAddressSnapshot;
  eta_minutes: number | null;
  is_cancellable: boolean;
  created_at: string;
  updated_at: string;
}

export interface OrderTrackingResponse {
  order_number: string;
  status: OrderStatus;
  restaurant_id: string;
  restaurant_name: string;
  items: OrderItemResponse[];
  total_inr: number;
  eta_minutes: number | null;
  is_cancellable: boolean;
  tracking_note: string;
  created_at: string;
  events: OrderEventResponse[];
}

export interface ConversationSummaryResponse {
  id: string;
  title: string;
  summary: string | null;
  created_at: string;
  updated_at: string;
}

export interface AgentMessageResponse {
  id: string;
  role: 'system' | 'user' | 'assistant' | 'tool' | string;
  content: string;
  provider: string | null;
  model: string | null;
  task_category: string | null;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface AgentToolInvocationResponse {
  id: string;
  tool_name: string;
  arguments_json: Record<string, unknown>;
  result_json: Record<string, unknown> | null;
  is_error: boolean;
  error_code: string | null;
  duration_ms: number | null;
  created_at: string;
}

export interface ConversationDetailResponse extends ConversationSummaryResponse {
  messages: AgentMessageResponse[];
  tool_invocations: AgentToolInvocationResponse[];
}

export interface ToolCallSummaryDTO {
  tool_name: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
  is_error: boolean;
  error_code: string | null;
}

export interface ChatResponse {
  conversation_id: string;
  message_id: string;
  reply: string;
  provider: string;
  model: string;
  tool_calls: ToolCallSummaryDTO[];
  safety_warnings: string[];
}

export interface InferenceStatusResponse {
  provider: string;
  model: string;
  environment: string;
  available: boolean;
  supports_tools: boolean;
  supports_streaming: boolean;
  detail: string | null;
  quota_remaining: string;
}

export interface WeatherInfo {
  temperature_c: number | null;
  condition: string;
  is_rainy: boolean;
  is_hot: boolean;
  is_cool: boolean;
  source: string;
}

export interface SuggestionDish {
  id: string;
  name: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_city: string;
  cuisine: string;
  price_inr: number;
  rating: string;
  veg_type: string;
  jain_friendly: boolean | null;
  spice_level: number | null;
  prep_minutes: number;
  allergens: string[];
  allergens_known: boolean;
}

export interface SuggestionsResponse {
  city: string;
  time_slot: string;
  local_time_ist: string;
  weather: WeatherInfo;
  headline: string;
  reason: string;
  suggested_cuisines: string[];
  items: SuggestionDish[];
}

export interface GroupOrderItemDTO {
  id: string;
  participant_name: string;
  dish_id: string;
  dish_name: string;
  veg_type: string;
  jain_friendly: boolean | null;
  quantity: number;
  unit_price_inr: number;
  line_total_inr: number;
  created_at: string;
}

export interface GroupOrderSummaryDTO {
  id: string;
  share_code: string;
  share_path: string;
  title: string;
  status: 'OPEN' | 'LOCKED' | 'CLOSED' | string;
  restaurant_id: string | null;
  restaurant_name: string | null;
  restaurant_city: string | null;
  item_count: number;
  subtotal_inr: number;
  created_at: string;
  expires_at: string;
}

export interface GroupOrderDetailDTO extends GroupOrderSummaryDTO {
  host_name: string;
  is_host: boolean;
  is_expired: boolean;
  participants: string[];
  items: GroupOrderItemDTO[];
}

export interface GroupOrderMergeResult {
  share_code: string;
  status: string;
  merged_count: number;
  skipped: Array<{
    participant_name: string;
    dish_id: string;
    dish_name: string;
    reason: string;
  }>;
  cart_total_inr: number;
}
