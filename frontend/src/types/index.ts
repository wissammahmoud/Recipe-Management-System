export interface User {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
}

export interface Ingredient {
  name: string;
  quantity: string;
  unit: string;
}

export interface InstructionStep {
  step: number;
  text: string;
}

export interface Recipe {
  id: string;
  user_id: string;
  name: string;
  description: string | null;
  ingredients: Ingredient[];
  instructions: InstructionStep[];
  cuisine_type: string | null;
  prep_time_minutes: number | null;
  cook_time_minutes: number | null;
  servings: number | null;
  difficulty: "easy" | "medium" | "hard" | null;
  image_url: string | null;
  is_ai_generated: boolean;
  public_link_token: string | null;
  source_url: string | null;
  embedding_status: string;
  created_at: string;
  updated_at: string;
  tags: string[];
}

export interface RecipeListItem {
  id: string;
  name: string;
  description: string | null;
  cuisine_type: string | null;
  difficulty: string | null;
  prep_time_minutes: number | null;
  cook_time_minutes: number | null;
  servings: number | null;
  image_url: string | null;
  is_ai_generated: boolean;
  updated_at: string;
  tags: string[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ShareInfo {
  id: string;
  recipe_id: string;
  shared_by_user_id: string;
  shared_with_user_id: string;
  permission: "view" | "edit";
  created_at: string;
}

export interface WSEvent {
  event: string;
  timestamp: string;
  payload: Record<string, unknown>;
}
