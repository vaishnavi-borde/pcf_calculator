"use client";

import { useState, useSyncExternalStore } from "react";
import {
  signInWithEmailAndPassword,
  createUserWithEmailAndPassword,
  sendPasswordResetEmail,
  GoogleAuthProvider,
  signInWithPopup,
} from "firebase/auth";
import { auth, isFirebaseConfigured, firebaseConfigError } from "@/lib/firebase";
import { useRouter } from "next/navigation";
import { Leaf, Loader2, AlertCircle, Eye, EyeOff, Sun, Moon } from "lucide-react";
import { usePreferences } from "@/lib/preferences";

type AuthMode = "login" | "register" | "reset";

interface FirebaseAuthError {
  code?: string;
  message?: string;
}

const emptySubscribe = () => () => {};

function mapFirebaseError(fbErr: FirebaseAuthError, fallback: string): string {
  switch (fbErr.code) {
    case "auth/popup-closed-by-user":
      return "Sign-in popup was closed.";
    case "auth/popup-blocked":
      return "Sign-in popup was blocked by the browser. Please allow popups for this site.";
    case "auth/unauthorized-domain": {
      const host = typeof window !== "undefined" ? window.location.hostname : "this domain";
      return `Domain "${host}" is not authorized in Firebase Authentication. Add it under Firebase Console -> Authentication -> Settings -> Authorized domains.`;
    }
    case "auth/invalid-api-key":
      return "Invalid Firebase API key. Verify NEXT_PUBLIC_FIREBASE_API_KEY in Vercel Environment Variables and redeploy.";
    case "auth/operation-not-allowed":
      return "This sign-in provider is disabled in Firebase Console -> Authentication -> Sign-in method.";
    case "auth/network-request-failed":
      return "Network error communicating with Firebase Authentication. Please check your connection and try again.";
    case "auth/email-already-in-use":
      return "An account with this email already exists.";
    case "auth/invalid-credential":
    case "auth/user-not-found":
    case "auth/wrong-password":
      return "Invalid email or password.";
    case "auth/weak-password":
      return "Password must be at least 6 characters.";
    default:
      return fbErr.message || fallback;
  }
}

export function LoginForm() {
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isGoogleLoading, setIsGoogleLoading] = useState(false);
  const router = useRouter();
  const { resolvedTheme, toggleTheme } = usePreferences();
  const mounted = useSyncExternalStore(emptySubscribe, () => true, () => false);

  const handleGoogleAuth = async () => {
    setError("");
    setMessage("");
    if (!auth || !isFirebaseConfigured) {
      setError(firebaseConfigError || "Firebase Authentication is not configured.");
      return;
    }
    setIsGoogleLoading(true);

    try {
      const provider = new GoogleAuthProvider();
      await signInWithPopup(auth, provider);
      router.push("/");
    } catch (err: unknown) {
      setError(mapFirebaseError(err as FirebaseAuthError, "Google authentication failed"));
    } finally {
      setIsGoogleLoading(false);
    }
  };

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    if (!auth || !isFirebaseConfigured) {
      setError(firebaseConfigError || "Firebase Authentication is not configured.");
      return;
    }
    setIsLoading(true);

    try {
      if (mode === "reset") {
        await sendPasswordResetEmail(auth, email);
        setMessage("Password reset email sent. Please check your inbox.");
        setMode("login");
      } else if (mode === "register") {
        await createUserWithEmailAndPassword(auth, email, password);
        router.push("/");
      } else {
        await signInWithEmailAndPassword(auth, email, password);
        router.push("/");
      }
    } catch (err: unknown) {
      setError(mapFirebaseError(err as FirebaseAuthError, "Authentication failed"));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="order-1 lg:order-2 flex-1 flex flex-col justify-center items-center pt-16 pb-6 px-4 sm:px-8 sm:py-10 lg:px-12 lg:py-12 bg-background relative">
      {/* Subtle Theme Switcher */}
      <div className="absolute top-4 right-4 sm:top-6 sm:right-6">
        <button
          type="button"
          data-carbon-burst="true"
          onClick={toggleTheme}
          aria-label={resolvedTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          title={resolvedTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          className="p-2.5 rounded-xl border border-border bg-card text-muted-foreground hover:text-foreground hover:bg-muted hover:border-primary/40 hover:-translate-y-0.5 hover:shadow-md hover:shadow-primary/10 active:translate-y-0 active:scale-[0.97] transition-all duration-150 shadow-2xs cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
        >
          {mounted && resolvedTheme === "dark" ? (
            <Sun className="w-4 h-4" />
          ) : (
            <Moon className="w-4 h-4" />
          )}
        </button>
      </div>

      <div className="w-full max-w-md mx-auto">
        {/* Brand & Heading */}
        <div className="flex flex-col items-center text-center mb-7 sm:mb-8 space-y-3.5">
          <div className="w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-gradient-to-br from-primary to-secondary flex items-center justify-center shadow-md shadow-primary/20">
            <Leaf className="w-6 h-6 sm:w-7 sm:h-7 text-white" aria-hidden="true" />
          </div>
          <div className="space-y-1">
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
              {mode === "login" && "Welcome back"}
              {mode === "register" && "Create an account"}
              {mode === "reset" && "Reset your password"}
            </h1>
            <p className="text-sm text-muted-foreground">
              {mode === "login" && "Sign in to PCF Calculator"}
              {mode === "register" && "Register to start calculating product footprints"}
              {mode === "reset" && "Enter your email to receive a reset link"}
            </p>
          </div>
        </div>

        <form onSubmit={handleAuth} className="space-y-4 sm:space-y-5">
          {error && (
            <div
              role="alert"
              className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-start gap-2.5 text-xs sm:text-sm text-rose-700 dark:text-rose-300"
            >
              <AlertCircle className="w-4 h-4 sm:w-5 sm:h-5 shrink-0 text-rose-500 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {message && (
            <div
              role="status"
              className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-start text-xs sm:text-sm text-emerald-700 dark:text-emerald-300"
            >
              <span>{message}</span>
            </div>
          )}

          {/* Email */}
          <div className="space-y-1.5">
            <label htmlFor="auth-email" className="text-xs sm:text-sm font-semibold text-foreground block ml-0.5">
              Email address
            </label>
            <input
              id="auth-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="w-full h-11 px-3.5 rounded-xl border border-border bg-card text-base sm:text-sm text-foreground placeholder:text-muted-foreground focus:bg-background focus:outline-none focus:ring-2 focus:ring-primary/25 focus:border-primary transition-all shadow-2xs"
              placeholder="name@company.com"
            />
          </div>

          {/* Password */}
          {mode !== "reset" && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between ml-0.5">
                <label htmlFor="auth-password" className="text-xs sm:text-sm font-semibold text-foreground">
                  Password
                </label>
                {mode === "login" && (
                  <button
                    type="button"
                    data-carbon-burst="true"
                    onClick={() => {
                      setMode("reset");
                      setError("");
                      setMessage("");
                    }}
                    className="text-xs font-medium text-primary hover:text-secondary hover:underline active:scale-[0.98] transition-all duration-150 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 rounded"
                  >
                    Forgot password?
                  </button>
                )}
              </div>

              <div className="relative">
                <input
                  id="auth-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete={mode === "register" ? "new-password" : "current-password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={6}
                  className="w-full h-11 pl-3.5 pr-11 rounded-xl border border-border bg-card text-base sm:text-sm text-foreground placeholder:text-muted-foreground focus:bg-background focus:outline-none focus:ring-2 focus:ring-primary/25 focus:border-primary transition-all shadow-2xs"
                  placeholder="••••••••"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-muted-foreground hover:text-foreground hover:bg-muted transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
                >
                  {showPassword ? (
                    <EyeOff className="w-4 h-4" aria-hidden="true" />
                  ) : (
                    <Eye className="w-4 h-4" aria-hidden="true" />
                  )}
                </button>
              </div>
            </div>
          )}

          {/* Primary Submit Button */}
          <button
            type="submit"
            data-carbon-burst="true"
            disabled={isLoading || isGoogleLoading}
            className="w-full h-11 px-4 bg-primary text-primary-foreground text-sm font-semibold rounded-xl hover:bg-primary/90 hover:-translate-y-0.5 hover:shadow-lg hover:shadow-primary/25 active:translate-y-0 active:scale-[0.985] transition-all duration-150 shadow-md shadow-primary/20 flex items-center justify-center disabled:opacity-70 disabled:hover:translate-y-0 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
          >
            {isLoading ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : mode === "login" ? (
              "Sign In"
            ) : mode === "register" ? (
              "Create Account"
            ) : (
              "Send Reset Link"
            )}
          </button>
        </form>

        {mode !== "reset" && (
          <>
            <div className="relative my-6">
              <div className="absolute inset-0 flex items-center">
                <span className="w-full border-t border-border" />
              </div>
              <div className="relative flex justify-center text-xs uppercase">
                <span className="bg-background px-3 text-muted-foreground font-semibold">
                  Or
                </span>
              </div>
            </div>

            <button
              type="button"
              data-carbon-burst="true"
              onClick={handleGoogleAuth}
              disabled={isLoading || isGoogleLoading}
              className="w-full h-11 px-4 bg-card border border-border text-foreground text-sm font-semibold rounded-xl hover:bg-muted/70 hover:border-primary/40 hover:-translate-y-0.5 hover:shadow-md hover:shadow-primary/10 active:translate-y-0 active:scale-[0.985] transition-all duration-150 shadow-2xs flex items-center justify-center disabled:opacity-70 disabled:hover:translate-y-0 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
            >
              {isGoogleLoading ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <>
                  <svg
                    className="w-5 h-5 mr-2.5 shrink-0"
                    viewBox="0 0 24 24"
                    fill="none"
                    xmlns="http://www.w3.org/2000/svg"
                    aria-hidden="true"
                  >
                    <path
                      d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                      fill="#4285F4"
                    />
                    <path
                      d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                      fill="#34A853"
                    />
                    <path
                      d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
                      fill="#FBBC05"
                    />
                    <path
                      d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                      fill="#EA4335"
                    />
                  </svg>
                  Continue with Google
                </>
              )}
            </button>
          </>
        )}

        <div className="mt-6 text-center text-sm">
          <span className="text-muted-foreground">
            {mode === "login"
              ? "Don't have an account?"
              : mode === "register"
              ? "Already have an account?"
              : "Remembered your password?"}
          </span>
          <button
            type="button"
            data-carbon-burst="true"
            onClick={() => {
              setMode(mode === "login" ? "register" : "login");
              setError("");
              setMessage("");
            }}
            className="ml-2 font-semibold text-primary hover:text-secondary hover:underline active:scale-[0.98] transition-all duration-150 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 rounded"
          >
            {mode === "login" ? "Sign Up" : "Sign In"}
          </button>
        </div>
      </div>
    </div>
  );
}
