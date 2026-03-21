import { useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useForm, useFieldArray } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Plus, Trash2, Loader2, ArrowLeft } from "lucide-react";
import { useRecipe, useUpdateRecipe } from "@/hooks/useRecipes";

const ingredientSchema = z.object({
  name: z.string().min(1, "Required"),
  quantity: z.string().min(1, "Required"),
  unit: z.string().min(1, "Required"),
});

const instructionSchema = z.object({
  step: z.number(),
  text: z.string().min(1, "Required"),
});

const recipeSchema = z.object({
  name: z.string().min(1, "Name is required").max(200),
  description: z.string().max(2000).optional().or(z.literal("")),
  cuisine_type: z.string().max(50).optional().or(z.literal("")),
  prep_time_minutes: z.coerce.number().min(0).optional().or(z.literal("")),
  cook_time_minutes: z.coerce.number().min(0).optional().or(z.literal("")),
  servings: z.coerce.number().min(1).optional().or(z.literal("")),
  difficulty: z.enum(["easy", "medium", "hard"]).optional().or(z.literal("")),
  ingredients: z.array(ingredientSchema).min(1, "Add at least one ingredient"),
  instructions: z.array(instructionSchema).min(1, "Add at least one step"),
});

type RecipeFormData = z.infer<typeof recipeSchema>;

export default function EditRecipePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { data: recipe, isLoading: loadingRecipe, isError } = useRecipe(id);
  const updateRecipe = useUpdateRecipe(id || "");

  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<RecipeFormData>({
    resolver: zodResolver(recipeSchema),
    defaultValues: {
      name: "",
      description: "",
      cuisine_type: "",
      ingredients: [{ name: "", quantity: "", unit: "" }],
      instructions: [{ step: 1, text: "" }],
    },
  });

  const ingredients = useFieldArray({ control, name: "ingredients" });
  const instructions = useFieldArray({ control, name: "instructions" });

  // Pre-fill form when recipe loads
  useEffect(() => {
    if (recipe) {
      reset({
        name: recipe.name,
        description: recipe.description || "",
        cuisine_type: recipe.cuisine_type || "",
        prep_time_minutes: recipe.prep_time_minutes ?? "",
        cook_time_minutes: recipe.cook_time_minutes ?? "",
        servings: recipe.servings ?? "",
        difficulty: recipe.difficulty || "",
        ingredients:
          recipe.ingredients.length > 0
            ? recipe.ingredients
            : [{ name: "", quantity: "", unit: "" }],
        instructions:
          recipe.instructions.length > 0
            ? recipe.instructions
            : [{ step: 1, text: "" }],
      });
    }
  }, [recipe, reset]);

  const onSubmit = (data: RecipeFormData) => {
    updateRecipe.mutate({
      name: data.name,
      description: data.description || null,
      cuisine_type: data.cuisine_type || null,
      prep_time_minutes: typeof data.prep_time_minutes === "number" ? data.prep_time_minutes : null,
      cook_time_minutes: typeof data.cook_time_minutes === "number" ? data.cook_time_minutes : null,
      servings: typeof data.servings === "number" ? data.servings : null,
      difficulty: data.difficulty && data.difficulty !== "" ? (data.difficulty as "easy" | "medium" | "hard") : null,
      ingredients: data.ingredients,
      instructions: data.instructions.map((s, i) => ({ step: i + 1, text: s.text })),
    });
  };

  if (loadingRecipe) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-8 animate-pulse">
        <div className="h-6 w-1/3 rounded bg-gray-200 mb-6" />
        <div className="space-y-4">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="h-10 rounded bg-gray-200" />
          ))}
        </div>
      </div>
    );
  }

  if (isError || !recipe) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-red-500">
        <p className="text-lg font-medium">Recipe not found</p>
        <button onClick={() => navigate("/dashboard")} className="mt-3 text-sm text-gray-500 hover:text-gray-700">
          Back to Dashboard
        </button>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl px-4 py-6 sm:px-6">
      <button
        onClick={() => navigate(-1)}
        className="mb-4 flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700"
      >
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      <h1 className="text-2xl font-bold text-gray-900 mb-6">Edit Recipe</h1>

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {/* Name */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Recipe Name *</label>
          <input
            {...register("name")}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
          {errors.name && <p className="mt-1 text-xs text-red-500">{errors.name.message}</p>}
        </div>

        {/* Description */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
          <textarea
            {...register("description")}
            rows={3}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        {/* Row: Cuisine, Difficulty */}
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Cuisine Type</label>
            <input
              {...register("cuisine_type")}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Difficulty</label>
            <select
              {...register("difficulty")}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100"
            >
              <option value="">Select...</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>
        </div>

        {/* Row: Prep, Cook, Servings */}
        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Prep (min)</label>
            <input type="number" {...register("prep_time_minutes")} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100" min={0} />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Cook (min)</label>
            <input type="number" {...register("cook_time_minutes")} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100" min={0} />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Servings</label>
            <input type="number" {...register("servings")} className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100" min={1} />
          </div>
        </div>

        {/* Ingredients */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <label className="text-sm font-medium text-gray-700">Ingredients *</label>
            <button
              type="button"
              onClick={() => ingredients.append({ name: "", quantity: "", unit: "" })}
              className="flex items-center gap-1 text-xs font-medium text-orange-600 hover:text-orange-700"
            >
              <Plus className="h-3 w-3" /> Add
            </button>
          </div>
          <div className="space-y-2">
            {ingredients.fields.map((field, index) => (
              <div key={field.id} className="flex gap-2">
                <input {...register(`ingredients.${index}.quantity`)} placeholder="Qty" className="w-20 rounded-lg border border-gray-300 px-2 py-2 text-sm focus:border-orange-400 focus:outline-none" />
                <input {...register(`ingredients.${index}.unit`)} placeholder="Unit" className="w-20 rounded-lg border border-gray-300 px-2 py-2 text-sm focus:border-orange-400 focus:outline-none" />
                <input {...register(`ingredients.${index}.name`)} placeholder="Ingredient" className="flex-1 rounded-lg border border-gray-300 px-2 py-2 text-sm focus:border-orange-400 focus:outline-none" />
                {ingredients.fields.length > 1 && (
                  <button type="button" onClick={() => ingredients.remove(index)} className="text-red-400 hover:text-red-600">
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Instructions */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <label className="text-sm font-medium text-gray-700">Instructions *</label>
            <button
              type="button"
              onClick={() => instructions.append({ step: instructions.fields.length + 1, text: "" })}
              className="flex items-center gap-1 text-xs font-medium text-orange-600 hover:text-orange-700"
            >
              <Plus className="h-3 w-3" /> Add Step
            </button>
          </div>
          <div className="space-y-2">
            {instructions.fields.map((field, index) => (
              <div key={field.id} className="flex gap-2 items-start">
                <span className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-orange-100 text-xs font-bold text-orange-600 mt-1">
                  {index + 1}
                </span>
                <textarea {...register(`instructions.${index}.text`)} placeholder={`Step ${index + 1}...`} rows={2} className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none" />
                {instructions.fields.length > 1 && (
                  <button type="button" onClick={() => instructions.remove(index)} className="mt-1 text-red-400 hover:text-red-600">
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Submit */}
        <button
          type="submit"
          disabled={updateRecipe.isPending}
          className="w-full rounded-lg bg-orange-500 py-3 text-sm font-semibold text-white hover:bg-orange-600 disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
        >
          {updateRecipe.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
          Save Changes
        </button>
      </form>
    </div>
  );
}
