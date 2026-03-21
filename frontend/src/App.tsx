import { Routes, Route, Navigate } from "react-router-dom";
import { useAuthCheck } from "@/hooks/useAuth";
import { Loader2 } from "lucide-react";

import AuthLayout from "@/components/layout/AuthLayout";
import AppLayout from "@/components/layout/AppLayout";

import LoginPage from "@/pages/LoginPage";
import RegisterPage from "@/pages/RegisterPage";
import Dashboard from "@/pages/Dashboard";
import RecipeDetailPage from "@/pages/RecipeDetailPage";
import CreateRecipePage from "@/pages/CreateRecipePage";
import EditRecipePage from "@/pages/EditRecipePage";
import DiscoverPage from "@/pages/DiscoverPage";
import AIFeaturesPage from "@/pages/AIFeaturesPage";
import PublicRecipeView from "@/pages/PublicRecipeView";

export default function App() {
  const { isLoading } = useAuthCheck();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-orange-500" />
          <p className="text-sm text-slate-500">Loading...</p>
        </div>
      </div>
    );
  }

  return (
    <Routes>
      {/* Public: no auth needed */}
      <Route path="/recipes/public/:token" element={<PublicRecipeView />} />

      {/* Auth pages: redirect to dashboard if already logged in */}
      <Route element={<AuthLayout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>

      {/* Protected pages: redirect to login if not authenticated */}
      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/recipes/new" element={<CreateRecipePage />} />
        <Route path="/recipes/:id/edit" element={<EditRecipePage />} />
        <Route path="/recipes/:id" element={<RecipeDetailPage />} />
        <Route path="/discover" element={<DiscoverPage />} />
        <Route path="/ai" element={<AIFeaturesPage />} />
      </Route>

      {/* Catch-all */}
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
