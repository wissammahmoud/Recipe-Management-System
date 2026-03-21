import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Plus,
  Heart,
  Bookmark,
  ChefHat,
  Share2,
  Clock,
  Sparkles,
  Search,
  UtensilsCrossed,
  Wand2,
  PenLine,
  X,
} from "lucide-react";
import { useRecipes, useSharedWithMe, useSearchRecipes } from "@/hooks/useRecipes";
import type { RecipeListItem } from "@/types";
import { cn } from "@/lib/utils";

const TABS = [
  { key: "all", label: "All Recipes", icon: UtensilsCrossed },
  { key: "favorite", label: "Favorites", icon: Heart },
  { key: "to_try", label: "To Try", icon: Bookmark },
  { key: "made_before", label: "Made Before", icon: ChefHat },
  { key: "shared", label: "Shared With Me", icon: Share2 },
] as const;

type TabKey = (typeof TABS)[number]["key"];

const DIFFICULTY_COLORS: Record<string, string> = {
  easy: "bg-green-100 text-green-700",
  medium: "bg-amber-100 text-amber-700",
  hard: "bg-red-100 text-red-700",
};

function RecipeCard({ recipe }: { recipe: RecipeListItem }) {
  return (
    <Link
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
        <h3 className="font-semibold text-gray-900 truncate group-hover:text-orange-600 transition-colors">
          {recipe.name}
        </h3>
        {recipe.cuisine_type && (
          <p className="mt-1 text-sm text-gray-500">{recipe.cuisine_type}</p>
        )}
        <div className="mt-3 flex items-center gap-3 text-xs text-gray-400">
          {recipe.difficulty && (
            <span
              className={cn(
                "rounded-full px-2 py-0.5 font-medium capitalize",
                DIFFICULTY_COLORS[recipe.difficulty] || "bg-gray-100 text-gray-600"
              )}
            >
              {recipe.difficulty}
            </span>
          )}
          {recipe.prep_time_minutes != null && (
            <span className="flex items-center gap-1">
              <Clock className="h-3 w-3" />
              {recipe.prep_time_minutes}m
            </span>
          )}
          {recipe.servings != null && (
            <span>{recipe.servings} servings</span>
          )}
        </div>
      </div>
    </Link>
  );
}

function RecipeGrid({ recipes }: { recipes: RecipeListItem[] }) {
  if (recipes.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-gray-400">
        <UtensilsCrossed className="h-16 w-16 mb-4" />
        <p className="text-lg font-medium">No recipes yet</p>
        <p className="mt-1 text-sm">Create your first recipe to get started!</p>
        <Link
          to="/recipes/new"
          className="mt-4 inline-flex items-center gap-2 rounded-lg bg-orange-500 px-4 py-2 text-sm font-medium text-white hover:bg-orange-600 transition-colors"
        >
          <Plus className="h-4 w-4" /> Create Recipe
        </Link>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {recipes.map((recipe) => (
        <RecipeCard key={recipe.id} recipe={recipe} />
      ))}
    </div>
  );
}

function Skeleton() {
  return (
    <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {Array.from({ length: 8 }).map((_, i) => (
        <div key={i} className="animate-pulse rounded-xl border border-gray-200 bg-white overflow-hidden">
          <div className="h-44 bg-gray-200" />
          <div className="p-4 space-y-2">
            <div className="h-4 w-3/4 rounded bg-gray-200" />
            <div className="h-3 w-1/2 rounded bg-gray-200" />
            <div className="h-3 w-1/3 rounded bg-gray-200" />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<TabKey>("all");
  const [page, setPage] = useState(1);
  const [searchQuery, setSearchQuery] = useState("");
  const [fabOpen, setFabOpen] = useState(false);

  const tagFilter = activeTab !== "all" && activeTab !== "shared" ? activeTab : undefined;
  const recipesQuery = useRecipes(page, 20, tagFilter);
  const sharedQuery = useSharedWithMe(page, 20);
  const searchResults = useSearchRecipes(searchQuery);

  const isSharedTab = activeTab === "shared";
  const isSearching = searchQuery.length > 0;
  const query = isSearching ? searchResults : isSharedTab ? sharedQuery : recipesQuery;

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      {/* Search Bar */}
      <div className="relative mb-6">
        <Search className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-gray-400" />
        <input
          type="text"
          placeholder="Search recipes..."
          value={searchQuery}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            setPage(1);
          }}
          className="w-full rounded-xl border border-gray-300 bg-white py-3 pl-10 pr-4 text-sm focus:border-orange-400 focus:outline-none focus:ring-2 focus:ring-orange-100 transition-colors"
        />
      </div>

      {/* Tab Bar */}
      {!isSearching && (
        <div className="mb-6 flex gap-1 overflow-x-auto rounded-xl bg-gray-100 p-1">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.key}
                onClick={() => {
                  setActiveTab(tab.key);
                  setPage(1);
                }}
                className={cn(
                  "flex items-center gap-2 whitespace-nowrap rounded-lg px-4 py-2 text-sm font-medium transition-colors",
                  activeTab === tab.key
                    ? "bg-white text-orange-600 shadow-sm"
                    : "text-gray-600 hover:text-gray-900"
                )}
              >
                <Icon className="h-4 w-4" />
                {tab.label}
              </button>
            );
          })}
        </div>
      )}

      {/* Content */}
      {query.isLoading ? (
        <Skeleton />
      ) : query.isError ? (
        <div className="flex flex-col items-center py-20 text-red-500">
          <p className="text-lg font-medium">Something went wrong</p>
          <button
            onClick={() => query.refetch()}
            className="mt-3 rounded-lg bg-red-50 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-100 transition-colors"
          >
            Retry
          </button>
        </div>
      ) : (
        <>
          <RecipeGrid recipes={(query.data?.items as RecipeListItem[]) || []} />
          {/* Pagination */}
          {query.data && query.data.total_pages > 1 && (
            <div className="mt-8 flex justify-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="rounded-lg border px-4 py-2 text-sm font-medium disabled:opacity-40 hover:bg-gray-50 transition-colors"
              >
                Previous
              </button>
              <span className="flex items-center px-4 text-sm text-gray-600">
                Page {page} of {query.data.total_pages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(query.data!.total_pages, p + 1))}
                disabled={page >= query.data.total_pages}
                className="rounded-lg border px-4 py-2 text-sm font-medium disabled:opacity-40 hover:bg-gray-50 transition-colors"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}

      {/* FAB backdrop */}
      {fabOpen && (
        <div
          className="fixed inset-0 z-40"
          onClick={() => setFabOpen(false)}
        />
      )}

      {/* FAB */}
      <div className="fixed bottom-6 right-6 z-50 flex flex-col items-end gap-3">
        {/* Options — visible when open */}
        {fabOpen && (
          <>
            <button
              onClick={() => { navigate("/ai"); setFabOpen(false); }}
              className="flex items-center gap-2 rounded-full bg-purple-500 px-4 py-2.5 text-sm font-semibold text-white shadow-lg hover:bg-purple-600 transition-colors animate-in fade-in slide-in-from-bottom-2 duration-150"
            >
              <Wand2 className="h-4 w-4" />
              AI Recipe
            </button>
            <button
              onClick={() => { navigate("/recipes/new"); setFabOpen(false); }}
              className="flex items-center gap-2 rounded-full bg-white px-4 py-2.5 text-sm font-semibold text-gray-700 shadow-lg border border-gray-200 hover:bg-gray-50 transition-colors animate-in fade-in slide-in-from-bottom-2 duration-150"
            >
              <PenLine className="h-4 w-4" />
              Manual Recipe
            </button>
          </>
        )}

        {/* Main FAB button */}
        <button
          onClick={() => setFabOpen(!fabOpen)}
          className={cn(
            "flex h-14 w-14 items-center justify-center rounded-full bg-orange-500 text-white shadow-lg hover:bg-orange-600 transition-all duration-200",
            fabOpen && "rotate-45"
          )}
          title="Create recipe"
        >
          {fabOpen ? <X className="h-6 w-6" /> : <Plus className="h-6 w-6" />}
        </button>
      </div>
    </div>
  );
}
