import { useParams, Link } from "react-router-dom";
import { Clock, Users, ChefHat } from "lucide-react";
import { usePublicRecipe } from "@/hooks/useRecipes";
import { cn } from "@/lib/utils";

const DIFFICULTY_COLORS: Record<string, string> = {
  easy: "bg-green-100 text-green-700",
  medium: "bg-amber-100 text-amber-700",
  hard: "bg-red-100 text-red-700",
};

export default function PublicRecipeView() {
  const { token } = useParams<{ token: string }>();
  const { data: recipe, isLoading, isError, refetch } = usePublicRecipe(token);

  if (isLoading) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8 animate-pulse">
        <div className="h-64 rounded-xl bg-gray-200 mb-6" />
        <div className="h-8 w-2/3 rounded bg-gray-200 mb-4" />
        <div className="h-4 w-1/3 rounded bg-gray-200" />
      </div>
    );
  }

  if (isError || !recipe) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen text-gray-500">
        <ChefHat className="h-16 w-16 mb-4 text-gray-300" />
        <p className="text-lg font-medium">Recipe not found</p>
        <p className="mt-1 text-sm">This link may have expired or been revoked.</p>
        <button
          onClick={() => refetch()}
          className="mt-4 rounded-lg bg-gray-100 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-200"
        >
          Try Again
        </button>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header bar */}
      <div className="border-b bg-white">
        <div className="mx-auto max-w-3xl px-4 py-3 flex items-center justify-between">
          <span className="text-sm font-semibold text-orange-600">Recipe Shared With You</span>
          <Link
            to="/login"
            className="rounded-lg bg-orange-500 px-4 py-1.5 text-sm font-medium text-white hover:bg-orange-600 transition-colors"
          >
            Sign up to save
          </Link>
        </div>
      </div>

      <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6">
        {/* Hero */}
        <div className="relative h-64 overflow-hidden rounded-xl bg-gradient-to-br from-orange-100 to-amber-50">
          <div className="absolute inset-0 flex items-center justify-center">
            <ChefHat className="h-20 w-20 text-orange-300" />
          </div>
          {recipe.image_url && (
            <img
              src={recipe.image_url}
              alt={recipe.name}
              onError={(e) => { e.currentTarget.style.display = "none"; }}
              className="absolute inset-0 h-full w-full object-cover"
            />
          )}
        </div>

        {/* Title & meta */}
        <div className="mt-6">
          <h1 className="text-3xl font-bold text-gray-900">{recipe.name}</h1>
          {recipe.description && <p className="mt-2 text-gray-600">{recipe.description}</p>}

          <div className="mt-4 flex flex-wrap items-center gap-3">
            {recipe.cuisine_type && (
              <span className="rounded-full bg-orange-100 px-3 py-1 text-sm font-medium text-orange-700">
                {recipe.cuisine_type}
              </span>
            )}
            {recipe.difficulty && (
              <span className={cn("rounded-full px-3 py-1 text-sm font-medium capitalize", DIFFICULTY_COLORS[recipe.difficulty])}>
                {recipe.difficulty}
              </span>
            )}
          </div>

          <div className="mt-4 flex flex-wrap gap-4 text-sm text-gray-500">
            {recipe.prep_time_minutes != null && (
              <span className="flex items-center gap-1"><Clock className="h-4 w-4" /> Prep: {recipe.prep_time_minutes}min</span>
            )}
            {recipe.cook_time_minutes != null && (
              <span className="flex items-center gap-1"><Clock className="h-4 w-4" /> Cook: {recipe.cook_time_minutes}min</span>
            )}
            {recipe.servings != null && (
              <span className="flex items-center gap-1"><Users className="h-4 w-4" /> {recipe.servings} servings</span>
            )}
          </div>
        </div>

        {/* Ingredients */}
        <div className="mt-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Ingredients</h2>
          <ul className="space-y-2">
            {recipe.ingredients.map((item, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-gray-700">
                <span className="mt-1 h-1.5 w-1.5 flex-shrink-0 rounded-full bg-orange-400" />
                <span>{item.quantity} {item.unit} <span className="font-medium">{item.name}</span></span>
              </li>
            ))}
          </ul>
        </div>

        {/* Instructions */}
        <div className="mt-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Instructions</h2>
          <ol className="space-y-4">
            {recipe.instructions.map((step, i) => (
              <li key={i} className="flex gap-3 text-sm text-gray-700">
                <span className="flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full bg-orange-100 text-xs font-bold text-orange-600">
                  {step.step || i + 1}
                </span>
                <span className="pt-0.5">{step.text}</span>
              </li>
            ))}
          </ol>
        </div>

        {/* CTA */}
        <div className="mt-12 rounded-xl bg-gradient-to-r from-orange-500 to-amber-500 p-6 text-center text-white">
          <h3 className="text-xl font-bold">Want to save this recipe?</h3>
          <p className="mt-2 text-sm text-orange-100">Create a free account to save, organize, and discover recipes.</p>
          <Link
            to="/register"
            className="mt-4 inline-block rounded-lg bg-white px-6 py-2.5 text-sm font-semibold text-orange-600 hover:bg-orange-50 transition-colors"
          >
            Sign Up Free
          </Link>
        </div>
      </div>
    </div>
  );
}
