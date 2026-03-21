import { useMutation, useQuery } from "@tanstack/react-query";
import toast from "react-hot-toast";
import api from "@/api/client";

/* ------------------------------------------------------------------ */
/*  AI Job response                                                    */
/* ------------------------------------------------------------------ */

interface AIJobResponse {
  job_id: string;
  warning?: string;
  existing_recipe_id?: string;
}

/* ------------------------------------------------------------------ */
/*  Generate recipe from prompt                                        */
/* ------------------------------------------------------------------ */

export function useGenerateRecipe() {
  return useMutation({
    mutationFn: async (prompt: string): Promise<AIJobResponse> => {
      const { data } = await api.post("/ai/generate", { prompt });
      return data;
    },
    onSuccess: () => {
      toast.success("Recipe generation started! You'll be notified when it's ready.");
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string }; status?: number } };
      if (axiosErr.response?.status === 429) {
        toast.error("AI daily limit reached. Try again tomorrow.");
      } else {
        toast.error(axiosErr.response?.data?.detail || "Failed to start generation");
      }
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Parse text into recipe                                             */
/* ------------------------------------------------------------------ */

export function useParseText() {
  return useMutation({
    mutationFn: async (text: string): Promise<AIJobResponse> => {
      const { data } = await api.post("/ai/parse-text", { text });
      return data;
    },
    onSuccess: () => {
      toast.success("Text parsing started!");
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string }; status?: number } };
      if (axiosErr.response?.status === 429) {
        toast.error("AI daily limit reached. Try again tomorrow.");
      } else {
        toast.error(axiosErr.response?.data?.detail || "Failed to parse text");
      }
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Recipe Q&A                                                         */
/* ------------------------------------------------------------------ */

export function useRecipeQA(recipeId: string) {
  return useMutation({
    mutationFn: async (question: string): Promise<AIJobResponse> => {
      const { data } = await api.post(`/ai/recipes/${recipeId}/qa`, { question });
      return data;
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string }; status?: number } };
      if (axiosErr.response?.status === 429) {
        toast.error("AI daily limit reached.");
      } else {
        toast.error(axiosErr.response?.data?.detail || "Failed to ask question");
      }
    },
  });
}

/* ------------------------------------------------------------------ */
/*  Image to recipe                                                    */
/* ------------------------------------------------------------------ */

export function useImageToRecipe() {
  return useMutation({
    mutationFn: async (file: File): Promise<AIJobResponse> => {
      const formData = new FormData();
      formData.append("file", file);
      const { data } = await api.post("/ai/from-image", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: () => {
      toast.success("Image processing started!");
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string }; status?: number } };
      if (axiosErr.response?.status === 429) {
        toast.error("AI daily limit reached.");
      } else {
        toast.error(axiosErr.response?.data?.detail || "Failed to process image");
      }
    },
  });
}

/* ------------------------------------------------------------------ */
/*  URL import                                                         */
/* ------------------------------------------------------------------ */

/* ------------------------------------------------------------------ */
/*  Nutrition estimate                                                 */
/* ------------------------------------------------------------------ */

export interface NutritionData {
  per_serving: {
    calories: number;
    protein_g: number;
    carbs_g: number;
    fat_g: number;
    fiber_g: number;
    sugar_g: number;
  };
  micros: {
    sodium_mg: number;
    potassium_mg: number;
    vitamin_c_mg: number;
    calcium_mg: number;
    iron_mg: number;
  };
  disclaimer: string;
  cached: boolean;
}

export function useNutritionEstimate(recipeId: string, enabled: boolean) {
  return useQuery<NutritionData>({
    queryKey: ["nutrition", recipeId],
    queryFn: async () => {
      const { data } = await api.get(`/ai/recipes/${recipeId}/nutrition`);
      return data;
    },
    enabled,
    staleTime: 1000 * 60 * 60 * 24, // 24h — backend caches 7 days
    retry: 1,
  });
}

/* ------------------------------------------------------------------ */
/*  URL import                                                         */
/* ------------------------------------------------------------------ */

export function useImportFromUrl() {
  return useMutation({
    mutationFn: async (url: string): Promise<AIJobResponse> => {
      const { data } = await api.post("/ai/from-url", { url });
      return data;
    },
    onSuccess: (data) => {
      if (data.warning === "already_imported") {
        toast("This URL was already imported.", { icon: "⚠️" });
      } else {
        toast.success("URL import started!");
      }
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string }; status?: number } };
      if (axiosErr.response?.status === 429) {
        toast.error("AI daily limit reached.");
      } else {
        toast.error(axiosErr.response?.data?.detail || "Failed to import from URL");
      }
    },
  });
}
