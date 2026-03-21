import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link } from "react-router-dom";
import { useRegister } from "@/hooks/useAuth";
import { cn } from "@/lib/utils";
import { ChefHat, Eye, EyeOff, Loader2 } from "lucide-react";
import { useState } from "react";

const registerSchema = z.object({
  display_name: z
    .string()
    .min(1, "Display name is required")
    .max(100, "Display name must be 100 characters or less"),
  email: z
    .string()
    .min(1, "Email is required")
    .email("Please enter a valid email"),
  password: z
    .string()
    .min(8, "Password must be at least 8 characters"),
});

type RegisterFormValues = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const registerMutation = useRegister();
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { display_name: "", email: "", password: "" },
  });

  const onSubmit = (data: RegisterFormValues) => {
    registerMutation.mutate(data);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 p-4">
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-400 to-amber-500 shadow-lg shadow-orange-500/20">
            <ChefHat className="h-8 w-8 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-white">Recipe Manager</h1>
          <p className="mt-1 text-sm text-slate-400">Create your account</p>
        </div>

        {/* Card */}
        <div className="rounded-2xl border border-slate-700/50 bg-slate-800/50 p-8 shadow-xl backdrop-blur-sm">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
            {/* Display Name */}
            <div>
              <label
                htmlFor="display_name"
                className="mb-1.5 block text-sm font-medium text-slate-300"
              >
                Display name
              </label>
              <input
                id="display_name"
                type="text"
                autoComplete="name"
                placeholder="Your name"
                {...register("display_name")}
                className={cn(
                  "w-full rounded-lg border bg-slate-900/50 px-4 py-2.5 text-sm text-white placeholder-slate-500",
                  "outline-none transition-all duration-200",
                  "focus:border-orange-500/50 focus:ring-2 focus:ring-orange-500/20",
                  errors.display_name
                    ? "border-red-500/50"
                    : "border-slate-600/50"
                )}
              />
              {errors.display_name && (
                <p className="mt-1.5 text-xs text-red-400">
                  {errors.display_name.message}
                </p>
              )}
            </div>

            {/* Email */}
            <div>
              <label
                htmlFor="email"
                className="mb-1.5 block text-sm font-medium text-slate-300"
              >
                Email
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                {...register("email")}
                className={cn(
                  "w-full rounded-lg border bg-slate-900/50 px-4 py-2.5 text-sm text-white placeholder-slate-500",
                  "outline-none transition-all duration-200",
                  "focus:border-orange-500/50 focus:ring-2 focus:ring-orange-500/20",
                  errors.email
                    ? "border-red-500/50"
                    : "border-slate-600/50"
                )}
              />
              {errors.email && (
                <p className="mt-1.5 text-xs text-red-400">
                  {errors.email.message}
                </p>
              )}
            </div>

            {/* Password */}
            <div>
              <label
                htmlFor="password"
                className="mb-1.5 block text-sm font-medium text-slate-300"
              >
                Password
              </label>
              <div className="relative">
                <input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="Min. 8 characters"
                  {...register("password")}
                  className={cn(
                    "w-full rounded-lg border bg-slate-900/50 px-4 py-2.5 pr-10 text-sm text-white placeholder-slate-500",
                    "outline-none transition-all duration-200",
                    "focus:border-orange-500/50 focus:ring-2 focus:ring-orange-500/20",
                    errors.password
                      ? "border-red-500/50"
                      : "border-slate-600/50"
                  )}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-300"
                  tabIndex={-1}
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" />
                  ) : (
                    <Eye className="h-4 w-4" />
                  )}
                </button>
              </div>
              {errors.password && (
                <p className="mt-1.5 text-xs text-red-400">
                  {errors.password.message}
                </p>
              )}
            </div>

            {/* Submit */}
            <button
              type="submit"
              disabled={registerMutation.isPending}
              className={cn(
                "flex w-full items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold text-white",
                "bg-gradient-to-r from-orange-500 to-amber-500",
                "shadow-lg shadow-orange-500/25",
                "transition-all duration-200",
                "hover:from-orange-600 hover:to-amber-600 hover:shadow-orange-500/40",
                "disabled:cursor-not-allowed disabled:opacity-60"
              )}
            >
              {registerMutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Creating account...
                </>
              ) : (
                "Create account"
              )}
            </button>
          </form>

          {/* Footer */}
          <p className="mt-6 text-center text-sm text-slate-400">
            Already have an account?{" "}
            <Link
              to="/login"
              className="font-medium text-orange-400 transition-colors hover:text-orange-300"
            >
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
