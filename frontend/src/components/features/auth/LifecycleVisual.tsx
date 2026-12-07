"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Package,
  Factory,
  Truck,
  Box,
  Activity,
  Recycle,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface LifecycleStageInfo {
  id: string;
  step: string;
  label: string;
  description: string;
  icon: React.ElementType;
}

const STAGES: LifecycleStageInfo[] = [
  {
    id: "materials",
    step: "01",
    label: "Raw Materials",
    description: "Understand the emissions associated with extracting and processing raw materials.",
    icon: Package,
  },
  {
    id: "manufacturing",
    step: "02",
    label: "Manufacturing",
    description: "Track emissions from component production and product assembly.",
    icon: Factory,
  },
  {
    id: "transport",
    step: "03",
    label: "Transportation",
    description: "Account for emissions generated while transporting materials and products.",
    icon: Truck,
  },
  {
    id: "packaging",
    step: "04",
    label: "Packaging",
    description: "Assess the environmental impact of packaging materials and production.",
    icon: Box,
  },
  {
    id: "use",
    step: "05",
    label: "Product Use",
    description: "Evaluate energy consumption and emissions throughout the product's use phase.",
    icon: Activity,
  },
  {
    id: "eol",
    step: "06",
    label: "End of Life",
    description: "Account for disposal, recycling, recovery, and end-of-life treatment.",
    icon: Recycle,
  },
];

interface TiltCoords {
  rx: number;
  ry: number;
}

export function LifecycleVisual() {
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [tilt, setTilt] = useState<Record<string, TiltCoords>>({});
  const containerRef = useRef<HTMLDivElement>(null);

  const activeId = hoveredId ?? selectedId;
  const activeStage = STAGES.find((s) => s.id === activeId) ?? null;

  // Close pinned popover on outside click/touch or Escape key
  useEffect(() => {
    if (!selectedId) return;

    const handleOutside = (e: MouseEvent | TouchEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setSelectedId(null);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setSelectedId(null);
      }
    };

    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("touchstart", handleOutside);
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("touchstart", handleOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [selectedId]);

  const handleIconClick = (stageId: string) => {
    setSelectedId((prev) => (prev === stageId ? null : stageId));
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLButtonElement>, stageId: string) => {
    if (e.pointerType === "touch") return;
    if (typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    const rect = e.currentTarget.getBoundingClientRect();
    const nx = ((e.clientX - rect.left) / rect.width) * 2 - 1; // -1 .. 1
    const ny = ((e.clientY - rect.top) / rect.height) * 2 - 1; // -1 .. 1
    setTilt((prev) => ({
      ...prev,
      [stageId]: {
        rx: Number((-ny * 10).toFixed(2)),
        ry: Number((nx * 10).toFixed(2)),
      },
    }));
  };

  const resetPointerTilt = (stageId: string) => {
    setTilt((prev) => {
      if (!prev[stageId]) return prev;
      const next = { ...prev };
      delete next[stageId];
      return next;
    });
  };

  return (
    <section
      aria-label="Carbon Traceability Lifecycle Overview"
      className="order-2 lg:order-1 w-full lg:w-[49%] xl:w-1/2 lg:min-h-screen bg-[#153127] dark:bg-[#0c1d17] text-white flex flex-col items-center justify-center px-5 py-8 sm:px-8 sm:py-10 lg:pl-10 lg:pr-20 lg:py-6 relative shrink-0 border-t lg:border-t-0 border-emerald-950/30 dark:border-emerald-900/40"
    >
      {/* Subtle restrained ambient mint glow (clipped inside dedicated backdrop layer) */}
      <div aria-hidden="true" className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-24 -right-24 w-80 h-80 bg-emerald-500/15 rounded-full blur-3xl" />
        <div className="absolute -bottom-28 -left-24 w-96 h-96 bg-teal-400/10 rounded-full blur-3xl" />
      </div>

      {/* Organic Flowing SVG Wave Divider along right desktop edge (theme-adaptive fill, non-overlapping) */}
      <div
        aria-hidden="true"
        className="hidden lg:block absolute top-0 -right-px bottom-0 w-16 xl:w-20 pointer-events-none z-20"
      >
        <svg
          viewBox="0 0 120 900"
          preserveAspectRatio="none"
          className="w-full h-full block"
        >
          <defs>
            <linearGradient id="pcf-wave-glow" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="rgba(110, 231, 183, 0.1)" />
              <stop offset="50%" stopColor="rgba(52, 211, 153, 0.78)" />
              <stop offset="100%" stopColor="rgba(110, 231, 183, 0.1)" />
            </linearGradient>
          </defs>

          {/* Background surface mask matching active theme (--background) */}
          <path
            d="M72,0 C110,165 28,300 68,450 C108,600 26,745 72,900 L120,900 L120,0 Z"
            fill="var(--background)"
          />

          {/* Base subtle emerald edge border */}
          <path
            d="M72,0 C110,165 28,300 68,450 C108,600 26,745 72,900"
            fill="none"
            stroke="rgba(52, 211, 153, 0.28)"
            strokeWidth="2.5"
          />

          {/* Animated restrained green energy stream along curve */}
          <path
            d="M72,0 C110,165 28,300 68,450 C108,600 26,745 72,900"
            fill="none"
            stroke="url(#pcf-wave-glow)"
            strokeWidth="3"
            strokeLinecap="round"
            className="pcf-wave-stream"
          />
        </svg>
      </div>

      <div ref={containerRef} className="relative z-10 w-full max-w-md mx-auto flex flex-col items-center">
        {/* Centered Header */}
        <header className="text-center space-y-2.5 mb-6 lg:mb-8">
          <h2 className="text-2xl sm:text-3xl lg:text-[34px] xl:text-4xl font-bold tracking-tight text-white">
            Carbon Traceability
          </h2>
          <p className="text-sm sm:text-[15px] text-emerald-100/80 leading-relaxed max-w-sm sm:max-w-md mx-auto">
            Calculate, verify, and report the full lifecycle emissions of your products with deterministic, transparent data.
          </p>
        </header>

        {/* Desktop Vertical Enlarged 3D Icon-Only Lifecycle Track (lg+) */}
        <div className="hidden lg:flex flex-col items-center relative py-1">
          {/* Vertical progression connector */}
          <div
            aria-hidden="true"
            className="absolute top-7 bottom-7 left-1/2 -translate-x-1/2 w-[3px] bg-gradient-to-b from-emerald-400/55 via-emerald-300/35 to-emerald-400/15 rounded-full"
          />

          <div className="flex flex-col items-center gap-3.5 xl:gap-4 relative z-10">
            {STAGES.map((stage) => {
              const Icon = stage.icon;
              const isSelected = selectedId === stage.id;
              const isActive = activeId === stage.id;
              const stageTilt = tilt[stage.id];

              const transformStyle = stageTilt
                ? `perspective(600px) rotateX(${stageTilt.rx}deg) rotateY(${stageTilt.ry}deg) translateY(-4px) scale(1.06)`
                : isActive
                ? "perspective(600px) translateY(-3px) scale(1.04)"
                : "perspective(600px) translateY(0px) scale(1)";

              const shadowStyle = isActive
                ? "0 18px 32px -10px rgba(3, 14, 10, 0.7), 0 0 22px rgba(52, 211, 153, 0.28), inset 0 1px 0 0 rgba(167, 243, 208, 0.45), inset 0 -2px 6px rgba(0, 0, 0, 0.35)"
                : "0 12px 22px -8px rgba(3, 14, 10, 0.58), 0 4px 10px -2px rgba(0, 0, 0, 0.35), inset 0 1px 0 0 rgba(167, 243, 208, 0.28), inset 0 -2px 6px rgba(0, 0, 0, 0.35)";

              return (
                <div
                  key={stage.id}
                  className="relative flex items-center justify-center"
                  onMouseEnter={() => setHoveredId(stage.id)}
                  onMouseLeave={() => {
                    setHoveredId((prev) => (prev === stage.id ? null : prev));
                    resetPointerTilt(stage.id);
                  }}
                >
                  <button
                    type="button"
                    data-carbon-burst="true"
                    onClick={() => handleIconClick(stage.id)}
                    onPointerMove={(e) => handlePointerMove(e, stage.id)}
                    onFocus={() => setHoveredId(stage.id)}
                    onBlur={() => {
                      setHoveredId((prev) => (prev === stage.id ? null : prev));
                      resetPointerTilt(stage.id);
                    }}
                    aria-label={stage.label}
                    aria-expanded={isActive}
                    aria-controls={`lifecycle-popover-${stage.id}`}
                    style={{
                      transform: transformStyle,
                      boxShadow: shadowStyle,
                      background: isActive
                        ? "linear-gradient(145deg, rgba(46, 125, 94, 0.96) 0%, rgba(25, 72, 54, 0.98) 100%)"
                        : "linear-gradient(145deg, rgba(34, 84, 65, 0.96) 0%, rgba(20, 54, 41, 0.98) 100%)",
                    }}
                    className={cn(
                      "w-16 h-16 xl:w-[68px] xl:h-[68px] rounded-[20px] flex items-center justify-center border transition-[transform,box-shadow,border-color] duration-200 ease-out cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 focus-visible:ring-offset-2 focus-visible:ring-offset-[#153127]",
                      isActive
                        ? "border-emerald-300/75 text-white"
                        : "border-emerald-300/25 text-emerald-100 hover:border-emerald-300/55"
                    )}
                  >
                    <Icon className="w-7 h-7 xl:w-8 xl:h-8 drop-shadow-xs" aria-hidden="true" />
                  </button>

                  {/* Hover / Click Popover (Desktop) */}
                  {isActive && (
                    <div
                      id={`lifecycle-popover-${stage.id}`}
                      role="region"
                      aria-label={stage.label}
                      className="absolute left-full ml-3.5 top-1/2 -translate-y-1/2 w-52 xl:w-60 rounded-xl border border-emerald-300/35 bg-[#0f241c]/95 backdrop-blur-md p-3.5 shadow-2xl text-left z-30 animate-in fade-in slide-in-from-left-1 duration-150"
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <div className="flex items-center gap-1.5 min-w-0">
                          <span className="text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded bg-emerald-400/20 text-emerald-200 shrink-0">
                            {stage.step}
                          </span>
                          <h3 className="text-xs font-semibold text-white truncate">
                            {stage.label}
                          </h3>
                        </div>
                        {isSelected && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedId(null);
                            }}
                            aria-label={`Close ${stage.label} details`}
                            className="p-0.5 rounded text-emerald-200/70 hover:text-white hover:bg-white/10 cursor-pointer"
                          >
                            <X className="w-3 h-3" />
                          </button>
                        )}
                      </div>
                      <p className="text-[11px] text-emerald-100/85 leading-relaxed">
                        {stage.description}
                      </p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Mobile / Tablet Compact Horizontal 3D Icon Row (< lg) */}
        <div className="w-full lg:hidden flex flex-col items-center">
          <div className="relative w-full max-w-md mx-auto">
            {/* Horizontal progression connector */}
            <div
              aria-hidden="true"
              className="absolute left-6 right-6 top-1/2 -translate-y-1/2 h-0.5 bg-gradient-to-r from-emerald-400/50 via-emerald-300/35 to-emerald-400/25 rounded-full"
            />

            <div className="grid grid-cols-6 gap-2 sm:gap-3 relative z-10 justify-items-center">
              {STAGES.map((stage) => {
                const Icon = stage.icon;
                const isActive = activeId === stage.id;

                return (
                  <button
                    key={stage.id}
                    type="button"
                    data-carbon-burst="true"
                    onClick={() => handleIconClick(stage.id)}
                    onMouseEnter={() => setHoveredId(stage.id)}
                    onMouseLeave={() => setHoveredId((prev) => (prev === stage.id ? null : prev))}
                    aria-label={stage.label}
                    aria-expanded={isActive}
                    style={{
                      boxShadow: isActive
                        ? "0 12px 20px -6px rgba(3, 14, 10, 0.65), 0 0 16px rgba(52, 211, 153, 0.28), inset 0 1px 0 0 rgba(167, 243, 208, 0.4)"
                        : "0 8px 16px -6px rgba(3, 14, 10, 0.55), inset 0 1px 0 0 rgba(167, 243, 208, 0.25)",
                      background: isActive
                        ? "linear-gradient(145deg, rgba(46, 125, 94, 0.96) 0%, rgba(25, 72, 54, 0.98) 100%)"
                        : "linear-gradient(145deg, rgba(34, 84, 65, 0.96) 0%, rgba(20, 54, 41, 0.98) 100%)",
                    }}
                    className={cn(
                      "w-12 h-12 sm:w-14 sm:h-14 rounded-2xl flex items-center justify-center border transition-all duration-200 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300",
                      isActive
                        ? "border-emerald-300/80 text-white -translate-y-0.5 scale-105"
                        : "border-emerald-300/25 text-emerald-100 hover:border-emerald-300/55"
                    )}
                  >
                    <Icon className="w-5 h-5 sm:w-6 sm:h-6" aria-hidden="true" />
                  </button>
                );
              })}
            </div>
          </div>

          {/* Mobile / Tablet Accessible Popover Card (only shown when active) */}
          {activeStage && (
            <div
              role="region"
              aria-label={activeStage.label}
              className="mt-4 w-full max-w-sm rounded-xl border border-emerald-300/35 bg-[#0f241c]/95 backdrop-blur-md p-3.5 shadow-lg text-left animate-in fade-in slide-in-from-top-1 duration-150"
            >
              <div className="flex items-center justify-between gap-2 mb-1">
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded bg-emerald-400/20 text-emerald-200">
                    {activeStage.step}
                  </span>
                  <h3 className="text-xs sm:text-sm font-semibold text-white">
                    {activeStage.label}
                  </h3>
                </div>
                {selectedId === activeStage.id && (
                  <button
                    type="button"
                    onClick={() => setSelectedId(null)}
                    aria-label={`Close ${activeStage.label} details`}
                    className="p-1 rounded text-emerald-200/70 hover:text-white hover:bg-white/10 cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
              <p className="text-xs text-emerald-100/85 leading-relaxed">
                {activeStage.description}
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
