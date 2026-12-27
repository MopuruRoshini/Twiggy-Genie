export type DietType = 'veg' | 'jain' | 'eggetarian' | 'nonveg';

export interface UserProfile {
  phone?: string | null;
  city: string;
  diet: DietType;
  allergens: string[];
  default_budget?: number | null;
  avatar_url?: string | null;
}

export interface UserPreferences {
  preferred_cuisines: string[];
  max_spice_level: number;
  max_delivery_minutes?: number | null;
  avoid_ingredients: string[];
  notes?: string | null;
  theme: 'light' | 'dark';
}

export interface Address {
  id: string;
  label: string;
  line1: string;
  line2?: string | null;
  city: string;
  pincode?: string | null;
  lat: number;
  lng: number;
  is_default: boolean;
  created_at: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_eval_user: boolean;
  profile: UserProfile;
  preferences: UserPreferences;
  addresses: Address[];
  created_at: string;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  untrusted_content_warning?: boolean;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  price_range_label: string;
  image_url?: string | null;
  eta_minutes?: number | null;
  distance_km?: number | null;
  avg_prep_minutes?: number | null;
  dish_count?: number | null;
  has_veg: boolean;
  has_jain: boolean;
  is_favorite: boolean;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  restaurant_name?: string | null;
  restaurant_city?: string | null;
  restaurant_is_open?: boolean | null;
  name: string;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
  price: number;
  prep_minutes: number;
  rating: number;
  is_available: boolean;
  category?: string | null;
  image_url?: string | null;
  eta_minutes?: number | null;
  diet_compatible?: boolean | null;
  allergen_safe?: boolean | null;
}

export interface CartItem {
  dish_id: string;
  dish_name: string;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
  quantity: number;
  unit_price: number;
  line_total: number;
  prep_minutes: number;
  image_url?: string | null;
}

export interface Cart {
  cart_id: string;
  restaurant_id?: string | null;
  restaurant_name?: string | null;
  restaurant_is_open?: boolean | null;
  restaurant_city?: string | null;
  address_id?: string | null;
  version: number;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total_amount: number;
  eta_minutes?: number | null;
  prep_minutes?: number | null;
  travel_minutes?: number | null;
  distance_km?: number | null;
  requires_high_value_confirm: boolean;
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total_amount: number;
  eta_minutes: number;
  prep_minutes: number;
  travel_minutes: number;
  distance_km: number;
  delivery_address: Record<string, any>;
  requires_high_value_confirm: boolean;
  high_value_warning?: string | null;
  budget_warning?: string | null;
  user_approved_at?: string | null;
  high_value_approved_at?: string | null;
}

export interface OrderApprovalResponse {
  confirmation_id: string;
  approved: boolean;
  user_approved: boolean;
  user_approved_at?: string | null;
  requires_high_value_confirm: boolean;
  high_value_approved: boolean;
  high_value_approved_at?: string | null;
  expires_at: string;
  total_amount: number;
  high_value_warning?: string | null;
}

export interface OrderStatusEvent {
  status: string;
  note?: string | null;
  created_at: string;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  veg_type: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Order {
  id: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_city: string;
  restaurant_image_url?: string | null;
  status: 'PLACED' | 'ACCEPTED' | 'PREPARING' | 'OUT_FOR_DELIVERY' | 'DELIVERED' | 'CANCELLED';
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total_amount: number;
  eta_minutes: number;
  prep_minutes: number;
  travel_minutes: number;
  distance_km: number;
  delivery_address_snapshot: Record<string, any>;
  notes?: string | null;
  cancelled_reason?: string | null;
  can_cancel: boolean;
  items: OrderItem[];
  status_history: OrderStatusEvent[];
  created_at: string;
  updated_at: string;
}

export interface PlatformStats {
  restaurants_count: number;
  open_restaurants_count: number;
  dishes_count: number;
  cities_count: number;
  cities: string[];
  cuisines: string[];
  average_rating: number;
  veg_dishes_count: number;
  jain_dishes_count: number;
}

export interface ToolTraceEntry {
  tool: string;
  args: Record<string, any>;
  ok: boolean;
  duration_ms: number;
  count?: number;
  error?: string | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'tool';
  content: string;
  tool_trace?: ToolTraceEntry[];
  metadata?: {
    recommended_dishes?: Dish[];
    preview?: OrderPreview | null;
    order?: Order | null;
    metrics?: {
      model: string;
      latency_ms: number;
      tool_calls: number;
      input_tokens: number;
      output_tokens: number;
      estimated_cost_usd: number;
    };
  };
  created_at: string;
}
