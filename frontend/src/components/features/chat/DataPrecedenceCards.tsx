"use client";

import React from "react";
import { Sparkles, Database, FileText, CheckCircle2 } from "lucide-react";
import { cn } from "@/lib/utils";

export type DataStrategy = "combination" | "manual" | "secondary";

interface DataPrecedenceCardsProps {
  value: DataStrategy;
  onChange: (mode: DataStrategy) => void;
  disabled?: boolean;
  className?: string;
}

interface ModeCardConfig {
  id: DataStrategy;
  title: string;
  badge?: string;
  description: string;
  detail: string;
  icon: React.ElementType;
}

const MODES: ModeCardConfig[] = [
  {
    id: "combination",
    title: "Combination",
    badge: "Recommended",
    description: "Use your data first and fill eligible gaps with compatible benchmark factors.",
    detail: "Prioritizes direct quantities and matches validated benchmark datasets for remaining items.",
    icon: Sparkles,
  },
  {
    id: "manual",
    title: "Manual Primary Only",
    description: "Use your own activity data and supplier information.",
    detail: "Secondary retrieval disabled; requires validated supplier emission factors or direct measurements.",
    icon: FileText,
  },
  {
    id: "secondary",
    title: "Secondary Benchmarks",
    description: "Use compatible factors from the available benchmark datasets.",
    detail: "Retrieves compatible factors from staged benchmark datasets for all planned activities.",
    icon: Database,
  },
];

export const DataPrecedenceCards: React.FC<DataPrecedenceCardsProps> = ({
  value,
  onChange,
  disabled = false,
  className,
}) => {
  return (
    <div className={cn("space-y-2", className)}>
      <div className="flex items-center justify-between">
        <label className="text-xs font-semibold text-foreground flex items-center gap-1.5">
          <Sparkles className="w-3.5 h-3.5 text-primary" />
          <span>Data Precedence Strategy</span>
        </label>
        <span className="text-[11px] text-muted-foreground">
          Selected: <strong className="text-primary uppercase">{value}</strong>
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
        {MODES.map((mode) => {
          const isSelected = value === mode.id;
          const Icon = mode.icon;

          return (
            <button
              key={mode.id}
              type="button"
              disabled={disabled}
              onClick={() => onChange(mode.id)}
              className={cn(
                "p-3 rounded-xl border text-left transition-all relative flex flex-col justify-between h-full group cursor-pointer",
                isSelected
                  ? "bg-primary/10 border-primary shadow-xs ring-1 ring-primary/40"
                  : "bg-background border-border/70 hover:border-border hover:bg-muted/30",
                disabled && "opacity-60 cursor-not-allowed"
              )}
            >
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <div className="flex items-center gap-1.5 font-semibold text-xs text-foreground">
                    <Icon className={cn("w-3.5 h-3.5", isSelected ? "text-primary" : "text-muted-foreground")} />
                    <span>{mode.title}</span>
                  </div>
                  {mode.badge && (
                    <span className="px-1.5 py-0.5 rounded-sm bg-primary/20 text-primary text-[10px] font-semibold">
                      {mode.badge}
                    </span>
                  )}
                </div>

                <p className="text-xs text-foreground/90 font-medium leading-snug">
                  {mode.description}
                </p>
                <p className="text-[11px] text-muted-foreground leading-relaxed mt-1">
                  {mode.detail}
                </p>
              </div>

              <div className="mt-2.5 pt-2 border-t border-border/40 flex items-center justify-between text-[10px]">
                <span className={cn(
                  "font-medium",
                  isSelected ? "text-primary" : "text-muted-foreground"
                )}>
                  {isSelected ? "Active Strategy" : "Click to select"}
                </span>
                {isSelected ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-primary shrink-0" />
                ) : (
                  <span className="w-3.5 h-3.5 rounded-full border border-border shrink-0 group-hover:border-primary/50" />
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
