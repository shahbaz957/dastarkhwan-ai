"use client";

import { FormEvent, Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { adminLogin, getAdminSession } from "@/lib/admin-api";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextPath = searchParams.get("next") || "/admin";

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getAdminSession().then((session) => {
      if (active && session?.ok) {
        const target = nextPath.startsWith("/admin") ? nextPath : "/admin";
        router.replace(target);
      }
    });
    return () => {
      active = false;
    };
  }, [nextPath, router]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await adminLogin(username.trim(), password);
      const target = nextPath.startsWith("/admin") ? nextPath : "/admin";
      router.replace(target);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Invalid admin credentials"
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="admin-shell min-h-screen flex items-center justify-center px-4 py-10">
      <div className="admin-card w-full max-w-md p-6 sm:p-8 space-y-6">
        <div className="text-center space-y-2">
          <div className="flex justify-center">
            <BrandLogo variant="navbar" />
          </div>
          <h1 className="text-2xl font-bold text-admin-text">Admin Sign In</h1>
          <p className="text-sm text-admin-text-muted">
            Sign in to access Staff &amp; Kitchen Operations
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label
              htmlFor="admin-username"
              className="block text-sm font-semibold text-admin-text"
            >
              Username
            </label>
            <input
              id="admin-username"
              type="text"
              autoComplete="username"
              required
              suppressHydrationWarning
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter admin username"
              className="w-full rounded-md border border-admin-border bg-admin-surface px-3.5 py-2.5 text-base text-admin-text"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="admin-password"
              className="block text-sm font-semibold text-admin-text"
            >
              Password
            </label>
            <input
              id="admin-password"
              type="password"
              autoComplete="current-password"
              required
              suppressHydrationWarning
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter admin password"
              className="w-full rounded-md border border-admin-border bg-admin-surface px-3.5 py-2.5 text-base text-admin-text"
            />
          </div>

          {error && (
            <div className="rounded-md border border-admin-danger-border bg-admin-danger-bg px-3.5 py-2.5 text-sm font-semibold text-admin-danger-text">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            suppressHydrationWarning
            className="admin-btn-primary w-full"
          >
            {submitting ? "Signing in..." : "Sign In to Admin Panel"}
          </button>
        </form>
      </div>
    </div>
  );
}

export default function AdminLoginPage() {
  return (
    <Suspense
      fallback={
        <div className="admin-shell min-h-screen flex items-center justify-center px-4">
          <div className="admin-card p-6 text-admin-text-muted">Loading...</div>
        </div>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
