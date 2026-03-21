import { useState } from "react";
import { Loader2, Zap, ChevronDown, Info } from "lucide-react";
import { useNutritionEstimate } from "@/hooks/useAI";
import { cn } from "@/lib/utils";

interface Props {
  recipeId: string;
  servings?: number | null;
}

interface MacroBarProps {
  label: string;
  value: number;
  unit: string;
  color: string;
  max: number;
}

function MacroBar({ label, value, unit, color, max }: MacroBarProps) {
  const pct = Math.min((value / max) * 100, 100);
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-slate-600">{label}</span>
        <span className="text-slate-500">
          {value % 1 === 0 ? value : value.toFixed(1)}{unit}
        </span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className={`h-full rounded-full ${color} transition-all duration-700`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export default function NutritionSection({ recipeId, servings }: Props) {
  // Auto-open and auto-fetch so nutrition is immediately visible
  const [revealed] = useState(true);
  const [open, setOpen] = useState(true);

  const { data, isLoading, isError } = useNutritionEstimate(recipeId, revealed);

  const handleToggle = () => {
    setOpen((prev) => !prev);
  };

  return (
    <div className="border-b border-gray-200 last:border-0">
      <button
        onClick={handleToggle}
        className="flex w-full items-center justify-between py-4 text-left font-semibold text-gray-900 hover:text-orange-600 transition-colors"
      >
        <div className="flex items-center gap-2">
          <Zap className="h-4 w-4 text-orange-400" />
          Nutrition (AI Estimated)
        </div>
        <ChevronDown
          className={cn("h-5 w-5 text-gray-400 transition-transform", open && "rotate-180")}
        />
      </button>

      {open && (
        <div className="pb-5">
          {isLoading && (
            <div className="flex items-center gap-2 py-4 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-orange-400" />
              Estimating nutrition with AI…
            </div>
          )}

          {isError && (
            <p className="py-2 text-sm text-red-500">
              Could not estimate nutrition. Try again later.
            </p>
          )}

          {data && (
            <div className="space-y-5">
              {/* Calorie spotlight */}
              <div className="rounded-xl bg-orange-50 px-4 py-3 space-y-3">
                <div className="flex items-center gap-4">
                  <div className="text-center">
                    <p className="text-3xl font-bold text-orange-600">
                      {data.per_serving.calories}
                    </p>
                    <p className="text-xs font-medium text-orange-400">kcal / serving</p>
                  </div>
                  <div className="flex-1 grid grid-cols-3 gap-2 text-center text-xs">
                    <div>
                      <p className="font-semibold text-slate-700">{data.per_serving.protein_g.toFixed(1)}g</p>
                      <p className="text-slate-400">Protein</p>
                    </div>
                    <div>
                      <p className="font-semibold text-slate-700">{data.per_serving.carbs_g.toFixed(1)}g</p>
                      <p className="text-slate-400">Carbs</p>
                    </div>
                    <div>
                      <p className="font-semibold text-slate-700">{data.per_serving.fat_g.toFixed(1)}g</p>
                      <p className="text-slate-400">Fat</p>
                    </div>
                  </div>
                </div>
                {servings && servings > 1 && (
                  <div className="border-t border-orange-100 pt-2 flex items-center justify-between text-xs text-slate-500">
                    <span>Total for {servings} servings</span>
                    <span className="font-semibold text-slate-700">
                      {data.per_serving.calories * servings} kcal ·{" "}
                      {(data.per_serving.protein_g * servings).toFixed(0)}g protein ·{" "}
                      {(data.per_serving.carbs_g * servings).toFixed(0)}g carbs ·{" "}
                      {(data.per_serving.fat_g * servings).toFixed(0)}g fat
                    </span>
                  </div>
                )}
              </div>

              {/* Macro bars */}
              <div className="space-y-3 px-1">
                <MacroBar label="Protein" value={data.per_serving.protein_g} unit="g" color="bg-blue-400" max={60} />
                <MacroBar label="Carbohydrates" value={data.per_serving.carbs_g} unit="g" color="bg-amber-400" max={150} />
                <MacroBar label="Fat" value={data.per_serving.fat_g} unit="g" color="bg-orange-400" max={80} />
                <MacroBar label="Fiber" value={data.per_serving.fiber_g} unit="g" color="bg-green-400" max={30} />
                <MacroBar label="Sugar" value={data.per_serving.sugar_g} unit="g" color="bg-pink-400" max={60} />
              </div>

              {/* Micros */}
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Micronutrients
                </p>
                <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 text-xs text-slate-600">
                  <div className="flex justify-between">
                    <span>Sodium</span>
                    <span className="font-medium">{data.micros.sodium_mg.toFixed(0)} mg</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Potassium</span>
                    <span className="font-medium">{data.micros.potassium_mg.toFixed(0)} mg</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Vitamin C</span>
                    <span className="font-medium">{data.micros.vitamin_c_mg.toFixed(1)} mg</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Calcium</span>
                    <span className="font-medium">{data.micros.calcium_mg.toFixed(0)} mg</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Iron</span>
                    <span className="font-medium">{data.micros.iron_mg.toFixed(1)} mg</span>
                  </div>
                </div>
              </div>

              {/* Disclaimer */}
              <div className="flex items-start gap-1.5 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-400">
                <Info className="mt-0.5 h-3 w-3 flex-shrink-0" />
                <span>{data.disclaimer}</span>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
