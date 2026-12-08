"use client";

import React, { useEffect, useRef } from "react";

interface CarbonParticle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  growth: number;
  alpha: number;
  age: number;
  life: number;
  color: string;
  isSmoke: boolean;
}

const MAX_PARTICLES = 90;
const TRAIL_THROTTLE_MS = 38;
const TRAIL_MIN_DISTANCE_SQ = 100; // 10px movement threshold

export const CarbonEffectsLayer: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    const coarsePointerQuery = window.matchMedia("(pointer: coarse)");

    let prefersReducedMotion = reducedMotionQuery.matches;
    let isTouchPrimary = coarsePointerQuery.matches;
    let isPageHidden = document.visibilityState === "hidden";

    let width = window.innerWidth;
    let height = window.innerHeight;
    let dpr = Math.min(window.devicePixelRatio || 1, 1.5);

    const resizeCanvas = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resizeCanvas();

    // Pre-render radial smoke puff sprites by RGB color to avoid per-frame createRadialGradient allocations
    const smokeSpriteCache = new Map<string, HTMLCanvasElement>();
    const getSmokeSprite = (rgb: string) => {
      const cached = smokeSpriteCache.get(rgb);
      if (cached) return cached;
      const offscreen = document.createElement("canvas");
      const size = 64;
      offscreen.width = size;
      offscreen.height = size;
      const octx = offscreen.getContext("2d");
      if (octx) {
        const half = size / 2;
        const grad = octx.createRadialGradient(half, half, 0, half, half, half);
        grad.addColorStop(0, `rgba(${rgb}, 1)`);
        grad.addColorStop(0.55, `rgba(${rgb}, 0.55)`);
        grad.addColorStop(1, `rgba(${rgb}, 0)`);
        octx.fillStyle = grad;
        octx.beginPath();
        octx.arc(half, half, half, 0, Math.PI * 2);
        octx.fill();
      }
      smokeSpriteCache.set(rgb, offscreen);
      return offscreen;
    };

    const particles: CarbonParticle[] = [];
    let rafId: number | null = null;
    let lastFrameTime = performance.now();
    let lastTrailTime = 0;
    let lastTrailX = -9999;
    let lastTrailY = -9999;

    const isDarkTheme = () => document.documentElement.classList.contains("dark");

    const spawnTrailParticle = (x: number, y: number) => {
      if (prefersReducedMotion || isTouchPrimary || isPageHidden) return;
      if (particles.length >= MAX_PARTICLES) return;

      const dark = isDarkTheme();
      const useMint = Math.random() < 0.2;
      const color = useMint
        ? dark
          ? "110, 231, 183"
          : "42, 138, 101"
        : dark
        ? "148, 163, 158"
        : "68, 78, 75";

      particles.push({
        x: x + (Math.random() - 0.5) * 4,
        y: y + (Math.random() - 0.5) * 4,
        vx: (Math.random() - 0.5) * 0.25,
        vy: -0.15 - Math.random() * 0.25,
        radius: 1.4 + Math.random() * 1.6,
        growth: 0.015,
        alpha: 0.14 + Math.random() * 0.1,
        age: 0,
        life: 340 + Math.random() * 160,
        color,
        isSmoke: false,
      });

      startLoop();
    };

    const spawnClickBurst = (x: number, y: number) => {
      if (prefersReducedMotion || isPageHidden) return;

      const dark = isDarkTheme();
      const count = 13;

      // Enforce particle cap cleanly by removing oldest trail particles first
      while (particles.length + count > MAX_PARTICLES && particles.length > 0) {
        particles.shift();
      }

      for (let i = 0; i < count; i++) {
        const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.45;
        const speed = 0.75 + Math.random() * 1.45;
        const useMint = i % 4 === 0;
        const color = useMint
          ? dark
            ? "110, 231, 183"
            : "37, 102, 77"
          : dark
          ? "138, 154, 148"
          : "58, 66, 64";

        particles.push({
          x: x + (Math.random() - 0.5) * 6,
          y: y + (Math.random() - 0.5) * 6,
          vx: Math.cos(angle) * speed,
          vy: Math.sin(angle) * speed - 0.55 - Math.random() * 0.45,
          radius: 3.2 + Math.random() * 3.8,
          growth: 0.055 + Math.random() * 0.04,
          alpha: 0.3 + Math.random() * 0.16,
          age: 0,
          life: 540 + Math.random() * 220,
          color,
          isSmoke: true,
        });
      }

      startLoop();
    };

    const renderFrame = (now: number) => {
      if (isPageHidden || prefersReducedMotion) {
        particles.length = 0;
        ctx.clearRect(0, 0, width, height);
        rafId = null;
        return;
      }

      const dt = Math.min(now - lastFrameTime, 48);
      lastFrameTime = now;
      const dtScale = dt / 16.667;

      ctx.clearRect(0, 0, width, height);

      for (let i = particles.length - 1; i >= 0; i--) {
        const p = particles[i];
        p.age += dt;
        if (p.age >= p.life) {
          particles.splice(i, 1);
          continue;
        }

        const progress = p.age / p.life;
        const fade = (1 - progress) * (1 - progress);
        const currentAlpha = p.alpha * fade;

        p.vx *= Math.pow(0.955, dtScale);
        p.vy = p.vy * Math.pow(0.96, dtScale) - (p.isSmoke ? 0.022 * dtScale : 0.008 * dtScale);
        p.x += p.vx * dtScale;
        p.y += p.vy * dtScale;
        p.radius += p.growth * dtScale;

        if (p.isSmoke) {
          const sprite = getSmokeSprite(p.color);
          const size = p.radius * 2;
          ctx.globalAlpha = currentAlpha;
          ctx.drawImage(sprite, p.x - p.radius, p.y - p.radius, size, size);
        } else {
          ctx.globalAlpha = currentAlpha;
          ctx.fillStyle = `rgb(${p.color})`;
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      ctx.globalAlpha = 1;

      if (particles.length > 0) {
        rafId = window.requestAnimationFrame(renderFrame);
      } else {
        rafId = null;
      }
    };

    const startLoop = () => {
      if (rafId !== null) return;
      lastFrameTime = performance.now();
      rafId = window.requestAnimationFrame(renderFrame);
    };

    const handlePointerMove = (e: PointerEvent) => {
      if (prefersReducedMotion || isTouchPrimary || isPageHidden) return;
      if (e.pointerType === "touch") return;

      const now = performance.now();
      if (now - lastTrailTime < TRAIL_THROTTLE_MS) return;

      const dx = e.clientX - lastTrailX;
      const dy = e.clientY - lastTrailY;
      if (dx * dx + dy * dy < TRAIL_MIN_DISTANCE_SQ) return;

      lastTrailTime = now;
      lastTrailX = e.clientX;
      lastTrailY = e.clientY;
      spawnTrailParticle(e.clientX, e.clientY);
    };

    const handleClick = (e: MouseEvent) => {
      if (prefersReducedMotion || isPageHidden) return;
      const rawTarget = e.target as HTMLElement | null;
      const trigger = rawTarget?.closest<HTMLElement>('[data-carbon-burst="true"]');
      if (!trigger) return;

      // Do not trigger effects on disabled controls
      if (
        (trigger as HTMLButtonElement).disabled ||
        trigger.getAttribute("aria-disabled") === "true"
      ) {
        return;
      }

      let bx = e.clientX;
      let by = e.clientY;
      if (bx === 0 && by === 0) {
        const rect = trigger.getBoundingClientRect();
        bx = rect.left + rect.width / 2;
        by = rect.top + rect.height / 2;
      }

      spawnClickBurst(bx, by);
    };

    const handleVisibilityChange = () => {
      isPageHidden = document.visibilityState === "hidden";
      if (isPageHidden && rafId !== null) {
        window.cancelAnimationFrame(rafId);
        rafId = null;
        particles.length = 0;
        ctx.clearRect(0, 0, width, height);
      }
    };

    const handleReducedMotionChange = (e: MediaQueryListEvent) => {
      prefersReducedMotion = e.matches;
      if (prefersReducedMotion && rafId !== null) {
        window.cancelAnimationFrame(rafId);
        rafId = null;
        particles.length = 0;
        ctx.clearRect(0, 0, width, height);
      }
    };

    const handlePointerMediaChange = (e: MediaQueryListEvent) => {
      isTouchPrimary = e.matches;
    };

    window.addEventListener("resize", resizeCanvas, { passive: true });
    window.addEventListener("pointermove", handlePointerMove, { passive: true });
    document.addEventListener("click", handleClick, { passive: true });
    document.addEventListener("visibilitychange", handleVisibilityChange);
    reducedMotionQuery.addEventListener("change", handleReducedMotionChange);
    coarsePointerQuery.addEventListener("change", handlePointerMediaChange);

    return () => {
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
      }
      window.removeEventListener("resize", resizeCanvas);
      window.removeEventListener("pointermove", handlePointerMove);
      document.removeEventListener("click", handleClick);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      reducedMotionQuery.removeEventListener("change", handleReducedMotionChange);
      coarsePointerQuery.removeEventListener("change", handlePointerMediaChange);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="fixed inset-0 pointer-events-none z-[60]"
    />
  );
};
