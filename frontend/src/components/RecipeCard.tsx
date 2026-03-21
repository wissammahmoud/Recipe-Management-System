import { useState } from "react";
import { Link } from "react-router-dom";
import { Clock, Users, ChefHat, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";
import type { RecipeListItem } from "@/types";

const DIFFICULTY_STYLES: Record<string, string> = {
  easy: "bg-green-100 text-green-700",
  medium: "bg-amber-100 text-amber-700",
  hard: "bg-red-100 text-red-700",
};

const PLACEHOLDER_GRADIENTS = [
  "from-orange-400 to-amber-300",
  "from-rose-400 to-pink-300",
  "from-emerald-400 to-teal-300",
  "from-violet-400 to-purple-300",
  "from-sky-400 to-cyan-300",
  "from-amber-400 to-yellow-300",
];

function getPlaceholderGradient(id: string): string {
  const hash = id.split("").reduce((acc, ch) => acc + ch.charCodeAt(0), 0);
  return PLACEHOLDER_GRADIENTS[hash % PLACEHOLDER_GRADIENTS.length];
}

interface RecipeCardProps {
  recipe: RecipeListItem;
}

export default function RecipeCard({ recipe }: RecipeCardProps) {
  const [imgFailed, setImgFailed] = useState(false);
  const showImage = recipe.image_url && !imgFailed;

  return (
    <Link
      to={`/recipes/${recipe.id}`}
      className="group relative flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition-all hover:shadow-lg hover:-translate-y-0.5"
    >
      {/* Image / Placeholder */}
      <div className="relative h-48 w-full overflow-hidden">
        {showImage ? (
          <img
            src={recipe.image_url!}
            alt={recipe.name}
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
          />
        ) : (
          <div
            className={cn(
              "flex h-full w-full items-center justify-center bg-gradient-to-br",
              getPlaceholderGradient(recipe.id)
            )}
          >
            <ChefHat className="h-12 w-12 text-white/70" />
          </div>
        )}

        {/* AI badge */}
        {recipe.is_ai_generated && (
          <span className="absolute left-3 top-3 flex items-center gap-1 rounded-full bg-violet-600/90 px-2.5 py-1 text-xs font-medium text-white backdrop-blur-sm">
            <Sparkles className="h-3 w-3" />
            AI
          </span>
        )}

        {/* Difficulty badge */}
        {recipe.difficulty && (
          <span
            className={cn(
              "absolute right-3 top-3 rounded-full px-2.5 py-1 text-xs font-medium capitalize",
              DIFFICULTY_STYLES[recipe.difficulty] ?? "bg-slate-100 text-slate-600"
            )}
          >
            {recipe.difficulty}
          </span>
        )}
      </div>

      {/* Content */}
      <div className="flex flex-1 flex-col gap-2 p-4">
        <h3 className="text-base font-semibold text-slate-900 line-clamp-1 group-hover:text-orange-600 transition-colors">
          {recipe.name}
        </h3>

        {recipe.description && (
          <p className="text-sm text-slate-500 line-clamp-2">{recipe.description}</p>
        )}

        {/* Meta row */}
        <div className="mt-auto flex items-center gap-3 pt-2 text-xs text-slate-500">
          {recipe.cuisine_type && (
            <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium text-slate-600">
              {recipe.cuisine_type}
            </span>
          )}
          {recipe.prep_time_minutes != null && (
            <span className="flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" />
              {recipe.prep_time_minutes}m
            </span>
          )}
          {recipe.servings != null && (
            <span className="flex items-center gap-1">
              <Users className="h-3.5 w-3.5" />
              {recipe.servings}
            </span>
          )}
        </div>
      </div>
    </Link>
  );
}
