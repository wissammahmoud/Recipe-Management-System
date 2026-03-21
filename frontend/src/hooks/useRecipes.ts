import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import api from "@/api/client";
import type {
  Recipe,
  RecipeListItem,
  PaginatedResponse,
  Ingredient,
  InstructionStep,
} from "@/types";

/* ------------------------------------------------------------------ */
/*  Request / Response types                                           */
/* ------------------------------------------------------------------ */

export interface RecipeCreateData {
  name: string;
  description?: string | null;
  cuisine_type?: string | null;
  prep_time_minutes?: number | null;
  cook_time_minutes?: number | null;
  servings?: number | null;
  difficulty?: "easy" | "medium" | "hard" | null;
  ingredients: Ingredient[];
  instructions: InstructionStep[];
}

export type RecipeUpdateData = RecipeCreateData;

export interface SearchFilters {
  cuisine_type?: string;
  difficulty?: string;
  tag?: string;
}

/* ------------------------------------------------------------------ */
/*  List own recipes                                                   */
/* ------------------------------------------------------------------ */

export function useRecipes(page = 1, pageSize = 20, tagFilter?: string) {
  return useQuery({
    queryKey: ["recipes", page, pageSize, tagFilter],
    queryFn: async (): Promise<PaginatedResponse<RecipeListItem>> => {
      const params: Record<string, string | number> = { page, page_size: pageSize };
      if (tagFilter) params.tag = tagFilter;
      const { data } = await api.get("/recipes", { params });
      return data;
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Single recipe                                                      */
/* ------------------------------------------------------------------ */

export function useRecipe(id: string | undefined) {
  return useQuery({
    queryKey: ["recipe", id],
    queryFn: async (): Promise<Recipe> => {
      const { data } = await api.get(`/recipes/${id}`);
      return data;
    },
    enabled: !!id,
  });
}

/* ------------------------------------------------------------------ */
/*  Create                                                             */
/* ------------------------------------------------------------------ */

export function useCreateRecipe() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (body: RecipeCreateData): Promise<Recipe> => {
      const { data } = await api.post("/recipes", body);
      return data;
    },
    onSuccess: (recipe) => {
      queryClient.invalidateQueries({ queryKey: ["recipes"] });
      toast.success("Recipe created!");
      navigate(`/recipes/${recipe.id}`);
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string } } };
      toast.error(axiosErr.response?.data?.detail || "Failed to create recipe");
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Update                                                             */
/* ------------------------------------------------------------------ */

export function useUpdateRecipe(id: string) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (body: RecipeUpdateData): Promise<Recipe> => {
      const { data } = await api.put(`/recipes/${id}`, body);
      return data;
    },
    onSuccess: (recipe) => {
      queryClient.invalidateQueries({ queryKey: ["recipes"] });
      queryClient.invalidateQueries({ queryKey: ["recipe", id] });
      toast.success("Recipe updated!");
      navigate(`/recipes/${recipe.id}`);
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string } } };
      toast.error(axiosErr.response?.data?.detail || "Failed to update recipe");
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Delete                                                             */
/* ------------------------------------------------------------------ */

export function useDeleteRecipe() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (id: string): Promise<void> => {
      await api.delete(`/recipes/${id}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recipes"] });
      toast.success("Recipe deleted");
      navigate("/dashboard");
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string } } };
      toast.error(axiosErr.response?.data?.detail || "Failed to delete recipe");
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Fork                                                               */
/* ------------------------------------------------------------------ */

export function useForkRecipe() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (id: string): Promise<Recipe> => {
      const { data } = await api.post(`/recipes/${id}/fork`);
      return data;
    },
    onSuccess: (recipe) => {
      queryClient.invalidateQueries({ queryKey: ["recipes"] });
      toast.success("Recipe forked!");
      navigate(`/recipes/${recipe.id}`);
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string } } };
      toast.error(axiosErr.response?.data?.detail || "Failed to fork recipe");
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Toggle tag (favorite / to_try / made_before)                       */
/* ------------------------------------------------------------------ */

export function useToggleTag() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      recipeId,
      tag,
      active,
    }: {
      recipeId: string;
      tag: string;
      active: boolean;
    }): Promise<void> => {
      if (active) {
        await api.post(`/recipes/${recipeId}/tags`, { tag });
      } else {
        await api.delete(`/recipes/${recipeId}/tags/${tag}`);
      }
    },
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: ["recipe", variables.recipeId] });
      queryClient.invalidateQueries({ queryKey: ["recipes"] });
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string } } };
      toast.error(axiosErr.response?.data?.detail || "Failed to update tag");
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Search                                                             */
/* ------------------------------------------------------------------ */

export function useSearchRecipes(
  query: string,
  filters: SearchFilters = {},
  page = 1,
  pageSize = 20
) {
  return useQuery({
    queryKey: ["search", query, filters, page, pageSize],
    queryFn: async (): Promise<PaginatedResponse<RecipeListItem>> => {
      const params: Record<string, string | number> = {
        q: query,
        page,
        page_size: pageSize,
      };
      if (filters.cuisine_type) params.cuisine_type = filters.cuisine_type;
      if (filters.difficulty) params.difficulty = filters.difficulty;
      if (filters.tag) params.tag = filters.tag;
      const { data } = await api.get("/search", { params });
      return data;
    },
    enabled: query.length > 0,
  });
}

/* ------------------------------------------------------------------ */
/*  Shared with me                                                     */
/* ------------------------------------------------------------------ */

export function useSharedWithMe(page = 1, pageSize = 20) {
  return useQuery({
    queryKey: ["shared-with-me", page, pageSize],
    queryFn: async (): Promise<PaginatedResponse<RecipeListItem>> => {
      const { data } = await api.get("/shared-with-me", {
        params: { page, page_size: pageSize },
      });
      return data;
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Public recipe (no auth)                                            */
/* ------------------------------------------------------------------ */

export function usePublicRecipe(token: string | undefined) {
  return useQuery({
    queryKey: ["public-recipe", token],
    queryFn: async (): Promise<Recipe> => {
      const { data } = await api.get(`/recipes/public/${token}`);
      return data;
    },
    enabled: !!token,
  });
}
