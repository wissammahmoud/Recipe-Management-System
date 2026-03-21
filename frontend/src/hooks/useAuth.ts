import { useMutation, useQuery } from "@tanstack/react-query";
import api from "@/api/client";
import { useAuthStore } from "@/store/authStore";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import type { User } from "@/types";

interface LoginData {
  email: string;
  password: string;
}

interface RegisterData {
  email: string;
  password: string;
  display_name: string;
}

export function useLogin() {
  const navigate = useNavigate();
  const setAuth = useAuthStore((s) => s.setAuth);

  return useMutation({
    mutationFn: async (data: LoginData) => {
      const res = await api.post("/auth/login", data);
      return res.data;
    },
    onSuccess: async (data) => {
      try {
        const userRes = await api.get<User>("/auth/me", {
          headers: { Authorization: `Bearer ${data.access_token}` },
        });
        setAuth(userRes.data, data.access_token);
        toast.success("Welcome back!");
        navigate("/dashboard");
      } catch {
        toast.error("Login failed. Please try again.");
      }
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string } } };
      toast.error(axiosErr.response?.data?.detail || "Login failed");
    },
  });
}

export function useRegister() {
  const navigate = useNavigate();
  const setAuth = useAuthStore((s) => s.setAuth);

  return useMutation({
    mutationFn: async (data: RegisterData) => {
      const res = await api.post("/auth/register", data);
      return res.data;
    },
    onSuccess: async (data) => {
      try {
        const userRes = await api.get<User>("/auth/me", {
          headers: { Authorization: `Bearer ${data.access_token}` },
        });
        setAuth(userRes.data, data.access_token);
        toast.success("Account created!");
        navigate("/dashboard");
      } catch {
        toast.error("Registration failed. Please try again.");
      }
    },
    onError: (error: unknown) => {
      const axiosErr = error as { response?: { data?: { detail?: string } } };
      toast.error(axiosErr.response?.data?.detail || "Registration failed");
    },
  });
}

export function useLogout() {
  const clearAuth = useAuthStore((s) => s.clearAuth);
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async () => {
      await api.post("/auth/logout");
    },
    onSettled: () => {
      clearAuth();
      navigate("/login");
    },
  });
}

export function useAuthCheck() {
  const setAuth = useAuthStore((s) => s.setAuth);
  const clearAuth = useAuthStore((s) => s.clearAuth);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);

  return useQuery({
    queryKey: ["auth", "check"],
    queryFn: async (): Promise<User | null> => {
      try {
        const { data } = await api.post("/auth/refresh");
        const userRes = await api.get<User>("/auth/me", {
          headers: { Authorization: `Bearer ${data.access_token}` },
        });
        setAuth(userRes.data, data.access_token);
        return userRes.data;
      } catch {
        clearAuth();
        return null;
      }
    },
    enabled: !isAuthenticated,
    retry: false,
    staleTime: Infinity,
  });
}
