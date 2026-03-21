import { useState } from "react";
import { Link } from "react-router-dom";
import { Search, Clock, Sparkles, UtensilsCrossed } from "lucide-react";
import { useSearchRecipes } from "@/hooks/useRecipes";
import type { RecipeListItem } from "@/types";
import { cn } from "@/lib/utils";

const DIFFICULTY_COLORS: Record<string, string> = {
  easy: "bg-green-100 text-green-700",
  medium: "bg-amber-100 text-amber-700",
  hard: "bg-red-100 text-red-700",
};

const CUISINES = ["Italian", "Indian", "Mexican", "Chinese", "Japanese", "Thai", "French", "American"];

export default function DiscoverPage() {
  const [query, setQuery] = useState("");
  const [cuisineFilter, setCuisineFilter] = useState<string | undefined>();
  const [difficultyFilter, setDifficultyFilter] = useState<string | undefined>();
  const [page, setPage] = useState(1);

  const searchResults = useSearchRecipes(
    query,
    { cuisine_type: cuisineFilter, difficulty: difficultyFilter },
    page,
    20
  );

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">Discover Recipes</h1>

      {/* Search */}
      <div className="relative mb-4">
        <Search className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-gray-400" />
        <input
          type="text"
          placeholder="Search for recipes, ingredients, or cuisines..."
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setPage(1);
          }}
          className="w-full rounded-xl border border-gray-300 bg-white py-3 pl-10 pr-4 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100"
        />
      </div>

      {/* Filters */}
      <div className="mb-6 flex flex-wrap gap-2">
        <select
          value={cuisineFilter || ""}
          onChange={(e) => {
            setCuisineFilter(e.target.value || undefined);
            setPage(1);
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none"
        >
          <option value="">All Cuisines</option>
          {CUISINES.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select
          value={difficultyFilter || ""}
          onChange={(e) => {
            setDifficultyFilter(e.target.value || undefined);
            setPage(1);
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-orange-400 focus:outline-none"
        >
          <option value="">All Difficulties</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
      </div>

      {/* Results */}
      {!query ? (
        <div className="flex flex-col items-center py-20 text-gray-400">
          <Search className="h-16 w-16 mb-4" />
          <p className="text-lg font-medium">Start typing to search</p>
          <p className="mt-1 text-sm">Try "pasta", "quick dinner", or "something warm for winter"</p>
        </div>
      ) : searchResults.isLoading ? (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="animate-pulse rounded-xl border border-gray-200 bg-white overflow-hidden">
              <div className="h-44 bg-gray-200" />
              <div className="p-4 space-y-2">
                <div className="h-4 w-3/4 rounded bg-gray-200" />
                <div className="h-3 w-1/2 rounded bg-gray-200" />
              </div>
            </div>
          ))}
        </div>
      ) : searchResults.isError ? (
        <div className="flex flex-col items-center py-20 text-red-500">
          <p className="text-lg font-medium">Search failed</p>
          <button
            onClick={() => searchResults.refetch()}
            className="mt-3 rounded-lg bg-red-50 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-100"
          >
            Retry
          </button>
        </div>
      ) : searchResults.data?.items.length === 0 ? (
        <div className="flex flex-col items-center py-20 text-gray-400">
          <UtensilsCrossed className="h-16 w-16 mb-4" />
          <p className="text-lg font-medium">No recipes found</p>
          <p className="mt-1 text-sm">Try a different search term or adjust your filters</p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {searchResults.data?.items.map((recipe: RecipeListItem) => (
              <Link
                key={recipe.id}
                to={`/recipes/${recipe.id}`}
                className="group block overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm transition-all hover:shadow-md hover:border-orange-300"
              >
                <div className="relative h-44 bg-gradient-to-br from-orange-100 to-amber-50">
                  <div className="absolute inset-0 flex items-center justify-center">
                    <UtensilsCrossed className="h-12 w-12 text-orange-300" />
                  </div>
                  {recipe.image_url && (
                    <img
                      src={recipe.image_url}
                      alt={recipe.name}
                      onError={(e) => { e.currentTarget.style.display = "none"; }}
                      className="absolute inset-0 h-full w-full object-cover transition-transform group-hover:scale-105"
                    />
                  )}
                  {recipe.is_ai_generated && (
                    <span className="absolute top-2 right-2 flex items-center gap-1 rounded-full bg-purple-500 px-2 py-0.5 text-xs font-medium text-white">
                      <Sparkles className="h-3 w-3" /> AI
                    </span>
                  )}
                </div>
                <div className="p-4">
                  <h3 className="font-semibold text-gray-900 truncate group-hover:text-orange-600">{recipe.name}</h3>
                  {recipe.cuisine_type && <p className="mt-1 text-sm text-gray-500">{recipe.cuisine_type}</p>}
                  <div className="mt-3 flex items-center gap-3 text-xs text-gray-400">
                    {recipe.difficulty && (
                      <span className={cn("rounded-full px-2 py-0.5 font-medium capitalize", DIFFICULTY_COLORS[recipe.difficulty] || "bg-gray-100 text-gray-600")}>
                        {recipe.difficulty}
                      </span>
                    )}
                    {recipe.prep_time_minutes != null && (
                      <span className="flex items-center gap-1"><Clock className="h-3 w-3" />{recipe.prep_time_minutes}m</span>
                    )}
                  </div>
                </div>
              </Link>
            ))}
          </div>
          {searchResults.data && searchResults.data.total_pages > 1 && (
            <div className="mt-8 flex justify-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="rounded-lg border px-4 py-2 text-sm font-medium disabled:opacity-40 hover:bg-gray-50"
              >
                Previous
              </button>
              <span className="flex items-center px-4 text-sm text-gray-600">
                Page {page} of {searchResults.data.total_pages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(searchResults.data!.total_pages, p + 1))}
                disabled={page >= searchResults.data.total_pages}
                className="rounded-lg border px-4 py-2 text-sm font-medium disabled:opacity-40 hover:bg-gray-50"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
