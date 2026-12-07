import { LifecycleVisual } from "@/components/features/auth/LifecycleVisual";
import { LoginForm } from "@/components/features/auth/LoginForm";
import { CarbonEffectsLayer } from "@/components/features/auth/CarbonEffectsLayer";

export default function LoginPage() {
  return (
    <main className="min-h-screen w-full flex flex-col lg:flex-row bg-background overflow-x-hidden relative">
      {/* Independent non-blocking carbon trail & click smoke canvas */}
      <CarbonEffectsLayer />

      {/* Auth Side (prioritized first on mobile/tablet, right side on desktop) */}
      <LoginForm />

      {/* Visual Side (compact strip below on mobile/tablet, left column on desktop) */}
      <LifecycleVisual />
    </main>
  );
}
