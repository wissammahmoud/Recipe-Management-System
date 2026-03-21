import { useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import {
  Clock,
  Users,
  ChefHat,
  Heart,
  Bookmark,
  Sparkles,
  Edit,
  Trash2,
  GitFork,
  Share2,
  ChevronDown,
  ExternalLink,
  ArrowLeft,
} from "lucide-react";
import { useRecipe, useDeleteRecipe, useForkRecipe, useToggleTag } from "@/hooks/useRecipes";
import { useAuthStore } from "@/store/authStore";
import { cn } from "@/lib/utils";
import RecipeQA from "@/components/RecipeQA";
import NutritionSection from "@/components/NutritionSection";

const DIFFICULTY_COLORS: Record<string, string> = {
  easy: "bg-green-100 text-green-700",
  medium: "bg-amber-100 text-amber-700",
  hard: "bg-red-100 text-red-700",
};

function CollapsibleSection({
  title,
  defaultOpen = false,
  children,
}: {
  title: string;
  defaultOpen?: boolean;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border-b border-gray-200 last:border-0">
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between py-4 text-left font-semibold text-gray-900 hover:text-orange-600 transition-colors"
      >
        {title}
        <ChevronDown
          className={cn("h-5 w-5 text-gray-400 transition-transform", open && "rotate-180")}
        />
      </button>
      {open && <div className="pb-4">{children}</div>}
    </div>
  );
}

export default function RecipeDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user } = useAuthStore();
  const { data: recipe, isLoading, isError, refetch } = useRecipe(id);
  const deleteMutation = useDeleteRecipe();
  const forkMutation = useForkRecipe();
  const toggleTag = useToggleTag();
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);

  if (isLoading) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8 animate-pulse">
        <div className="h-64 rounded-xl bg-gray-200 mb-6" />
        <div className="h-8 w-2/3 rounded bg-gray-200 mb-4" />
        <div className="h-4 w-1/3 rounded bg-gray-200 mb-8" />
        <div className="space-y-3">
          <div className="h-4 w-full rounded bg-gray-200" />
          <div className="h-4 w-5/6 rounded bg-gray-200" />
          <div className="h-4 w-4/6 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  if (isError || !recipe) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-red-500">
        <p className="text-lg font-medium">Recipe not found</p>
        <button
          onClick={() => refetch()}
          className="mt-3 rounded-lg bg-red-50 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-100"
        >
          Retry
        </button>
        <Link to="/dashboard" className="mt-2 text-sm text-gray-500 hover:text-gray-700">
          Back to Dashboard
        </Link>
      </div>
    );
  }

  const isOwner = user?.id === recipe.user_id;
  const hasFavorite = recipe.tags.includes("favorite");
  const hasToTry = recipe.tags.includes("to_try");
  const hasMadeBefore = recipe.tags.includes("made_before");

  const handleToggleTag = (tag: string, active: boolean) => {
    toggleTag.mutate({ recipeId: recipe.id, tag, active });
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6">
      {/* Back button */}
      <button
        onClick={() => navigate(-1)}
        className="mb-4 flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700 transition-colors"
      >
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      {/* Hero image */}
      <div className="relative h-64 sm:h-80 overflow-hidden rounded-xl bg-gradient-to-br from-orange-100 to-amber-50">
        {recipe.image_url && !imgFailed ? (
          <img
            src={recipe.image_url}
            alt={recipe.name}
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full items-center justify-center">
            <ChefHat className="h-20 w-20 text-orange-300" />
          </div>
        )}
        {recipe.is_ai_generated && (
          <span className="absolute top-3 right-3 flex items-center gap-1 rounded-full bg-purple-500 px-3 py-1 text-sm font-medium text-white">
            <Sparkles className="h-4 w-4" /> AI Generated
          </span>
        )}
      </div>

      {/* Title & meta */}
      <div className="mt-6">
        <h1 className="text-3xl font-bold text-gray-900">{recipe.name}</h1>
        {recipe.description && (
          <p className="mt-2 text-gray-600">{recipe.description}</p>
        )}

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
            <span className="flex items-center gap-1">
              <Clock className="h-4 w-4" /> Prep: {recipe.prep_time_minutes}min
            </span>
          )}
          {recipe.cook_time_minutes != null && (
            <span className="flex items-center gap-1">
              <Clock className="h-4 w-4" /> Cook: {recipe.cook_time_minutes}min
            </span>
          )}
          {recipe.servings != null && (
            <span className="flex items-center gap-1">
              <Users className="h-4 w-4" /> {recipe.servings} servings
            </span>
          )}
        </div>

        {recipe.source_url && (
          <a
            href={recipe.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-2 inline-flex items-center gap-1 text-sm text-blue-500 hover:underline"
          >
            <ExternalLink className="h-3 w-3" /> Source
          </a>
        )}
      </div>

      {/* Action buttons */}
      <div className="mt-6 flex flex-wrap gap-2">
        <button
          onClick={() => handleToggleTag("favorite", !hasFavorite)}
          className={cn(
            "flex items-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium transition-colors",
            hasFavorite ? "border-red-300 bg-red-50 text-red-600" : "border-gray-300 text-gray-600 hover:bg-gray-50"
          )}
        >
          <Heart className={cn("h-4 w-4", hasFavorite && "fill-current")} />
          Favorite
        </button>
        <button
          onClick={() => handleToggleTag("to_try", !hasToTry)}
          className={cn(
            "flex items-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium transition-colors",
            hasToTry ? "border-amber-300 bg-amber-50 text-amber-600" : "border-gray-300 text-gray-600 hover:bg-gray-50"
          )}
        >
          <Bookmark className={cn("h-4 w-4", hasToTry && "fill-current")} />
          To Try
        </button>
        <button
          onClick={() => handleToggleTag("made_before", !hasMadeBefore)}
          className={cn(
            "flex items-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium transition-colors",
            hasMadeBefore ? "border-green-300 bg-green-50 text-green-600" : "border-gray-300 text-gray-600 hover:bg-gray-50"
          )}
        >
          <ChefHat className={cn("h-4 w-4", hasMadeBefore && "fill-current")} />
          Made Before
        </button>
        <button
          onClick={() => forkMutation.mutate(recipe.id)}
          disabled={forkMutation.isPending}
          className="flex items-center gap-1.5 rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50 transition-colors"
        >
          <GitFork className="h-4 w-4" /> Fork
        </button>
        {isOwner && (
          <>
            <Link
              to={`/recipes/${recipe.id}/edit`}
              className="flex items-center gap-1.5 rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50 transition-colors"
            >
              <Edit className="h-4 w-4" /> Edit
            </Link>
            <button
              onClick={() => setShowDeleteConfirm(true)}
              className="flex items-center gap-1.5 rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-500 hover:bg-red-50 transition-colors"
            >
              <Trash2 className="h-4 w-4" /> Delete
            </button>
          </>
        )}
      </div>

      {/* Delete confirmation */}
      {showDeleteConfirm && (
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm text-red-700">Are you sure you want to delete this recipe?</p>
          <div className="mt-3 flex gap-2">
            <button
              onClick={() => deleteMutation.mutate(recipe.id)}
              disabled={deleteMutation.isPending}
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
            >
              {deleteMutation.isPending ? "Deleting..." : "Yes, delete"}
            </button>
            <button
              onClick={() => setShowDeleteConfirm(false)}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* Recipe content sections */}
      <div className="mt-8 divide-y divide-gray-200 rounded-xl border border-gray-200 bg-white px-6">
        <CollapsibleSection title="Ingredients" defaultOpen>
          <ul className="space-y-2">
            {recipe.ingredients.map((item, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-gray-700">
                <span className="mt-1 h-1.5 w-1.5 flex-shrink-0 rounded-full bg-orange-400" />
                <span>
                  {item.quantity} {item.unit} <span className="font-medium">{item.name}</span>
                </span>
              </li>
            ))}
            {recipe.ingredients.length === 0 && (
              <li className="text-sm text-gray-400 italic">No ingredients listed</li>
            )}
          </ul>
        </CollapsibleSection>

        <CollapsibleSection title="Instructions" defaultOpen>
          <ol className="space-y-4">
            {recipe.instructions.map((step, i) => (
              <li key={i} className="flex gap-3 text-sm text-gray-700">
                <span className="flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full bg-orange-100 text-xs font-bold text-orange-600">
                  {step.step || i + 1}
                </span>
                <span className="pt-0.5">{step.text}</span>
              </li>
            ))}
            {recipe.instructions.length === 0 && (
              <li className="text-sm text-gray-400 italic">No instructions listed</li>
            )}
          </ol>
        </CollapsibleSection>

        {recipe.description && (
          <CollapsibleSection title="Notes">
            <p className="text-sm text-gray-700">{recipe.description}</p>
          </CollapsibleSection>
        )}

        <NutritionSection recipeId={recipe.id} servings={recipe.servings} />
      </div>

      {/* Recipe Q&A chat */}
      <RecipeQA recipeId={recipe.id} />
    </div>
  );
}
