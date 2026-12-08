"use client";

import React, { useState } from "react";
import {
  Layers,
  ChevronDown,
  ChevronUp,
  SlidersHorizontal,
  CheckCircle2,
  AlertCircle,
  HelpCircle,
  Database,
  ShieldAlert,
  Calculator,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { SelectDropdown, DropdownOption } from "./SelectDropdown";
import { DataPrecedenceCards, DataStrategy } from "./DataPrecedenceCards";

export interface ActivityClarification {
  origin?: string;
  mode?: string;
  productForm?: string;
  efId?: string;
  efValue?: string;
  efUnit?: string;
  directEmissions?: string;
  provenance?: string;
}

interface ActivityDataSectionProps {
  workflowState: any;
  quantities: Record<string, string>;
  onQuantityChange: (reqId: string, val: string) => void;
  units: Record<string, string>;
  onUnitChange: (reqId: string, unit: string) => void;
  clarifications: Record<string, ActivityClarification>;
  onClarificationChange: (reqId: string, field: keyof ActivityClarification, val: string) => void;
  dataStrategy: DataStrategy;
  onDataStrategyChange: (mode: DataStrategy) => void;
  onSubmit: () => void;
  loading: boolean;
  submissionError: string | null;
  isOpen: boolean;
  onToggleOpen: () => void;
}

const ORIGIN_OPTIONS: DropdownOption[] = [
  { value: "", label: "Origin: Unspecified", description: "Auto-matched secondary benchmark" },
  { value: "primary", label: "Virgin / Primary Material", description: "Virgin production from raw ore/petroleum" },
  { value: "recycled", label: "Recycled / Closed-Loop", description: "Secondary scrap / recycled content" },
];

const TRANSPORT_OPTIONS: DropdownOption[] = [
  { value: "", label: "Mode: Unspecified", description: "Fleet average benchmark" },
  { value: "Diesel Van", label: "Light Commercial Van (Class I/II)", description: "Local urban and regional delivery" },
  { value: "HGV", label: "Heavy Goods Vehicle (Rigid/Articulated)", description: "Long-haul highway freight" },
  { value: "Rail", label: "Freight Rail", description: "Low-emission rail transport" },
  { value: "Air", label: "Air Freight", description: "High-speed air cargo" },
];

const RESIN_OPTIONS: DropdownOption[] = [
  { value: "", label: "Resin: Any / Unspecified" },
  { value: "HDPE", label: "HDPE (High-Density Polyethylene)" },
  { value: "PET", label: "PET (Polyethylene Terephthalate)" },
  { value: "PVC", label: "PVC (Polyvinyl Chloride)" },
];

export const ActivityDataSection: React.FC<ActivityDataSectionProps> = React.memo(({
  workflowState,
  quantities,
  onQuantityChange,
  units,
  onUnitChange,
  clarifications,
  onClarificationChange,
  dataStrategy,
  onDataStrategyChange,
  onSubmit,
  loading,
  submissionError,
  isOpen,
  onToggleOpen,
}) => {
  const [expandedAdvanced, setExpandedAdvanced] = useState<Record<string, boolean>>({});
  const [collapsedStages, setCollapsedStages] = useState<Record<string, boolean>>({});

  const toggleAdvanced = (reqId: string) => {
    setExpandedAdvanced((prev) => ({ ...prev, [reqId]: !prev[reqId] }));
  };

  const toggleStage = (stageId: string) => {
    setCollapsedStages((prev) => ({ ...prev, [stageId]: !prev[stageId] }));
  };

  const stages = workflowState?.lifecycle_plan?.stages?.filter((s: any) => s.applicable !== false) || [];

  // Summary counts
  let totalRequirements = 0;
  let filledRequirements = 0;
  stages.forEach((stage: any) => {
    stage.required_activity_data?.forEach((req: any) => {
      totalRequirements++;
      const val = quantities[req.id];
      if (val !== undefined && val.trim() !== "") {
        filledRequirements++;
      }
    });
  });

  const isMaterialReq = (label: string) => {
    const l = label.toLowerCase();
    return l.includes("steel") || l.includes("plastic") || l.includes("copper") || l.includes("aluminum") || l.includes("metal") || l.includes("wood") || l.includes("foam");
  };

  const isTransportReq = (label: string) => {
    const l = label.toLowerCase();
    return l.includes("transport") || l.includes("distance") || l.includes("freight") || l.includes("shipping") || l.includes("delivery");
  };

  if (!isOpen) {
    return (
      <div className="bg-card border border-border rounded-2xl p-4 flex items-center justify-between text-xs max-w-4xl mx-auto shadow-xs animate-in fade-in duration-150">
        <div className="flex items-center gap-3 text-foreground font-medium">
          <div className="w-8 h-8 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center shrink-0">
            <CheckCircle2 className="w-4 h-4" />
          </div>
          <div>
            <div className="font-semibold text-foreground flex items-center gap-2">
              <span>Activity Data Recorded</span>
              <span className="text-[11px] font-mono text-muted-foreground">
                ({filledRequirements}/{totalRequirements} entered)
              </span>
            </div>
            <div className="text-[11px] text-muted-foreground mt-0.5">
              Precedence Mode: <strong className="text-primary uppercase">{dataStrategy}</strong>
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={onToggleOpen}
          className="px-3.5 py-1.5 rounded-xl border border-border text-foreground hover:bg-muted font-semibold flex items-center gap-1.5 cursor-pointer text-xs transition-colors shrink-0"
        >
          <span>Review / Edit Data</span>
          <ChevronDown className="w-3.5 h-3.5 text-muted-foreground" />
        </button>
      </div>
    );
  }

  return (
    <div className="bg-card border border-border rounded-2xl shadow-xs p-3.5 sm:p-6 max-w-4xl mx-auto space-y-5 sm:space-y-6 animate-in fade-in duration-200">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-border">
        <div>
          <h2 className="text-base font-bold text-foreground flex items-center gap-2">
            <Layers className="w-4 h-4 text-primary" />
            <span>2. Activity Data Collection</span>
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Enter physical activity quantities for each stage of <span className="font-semibold text-foreground">{workflowState?.product_name || "your product"}</span>.
          </p>
        </div>

        <div className="flex items-center gap-2.5 self-start sm:self-auto">
          <div className="text-right text-xs">
            <span className="text-muted-foreground">Progress: </span>
            <span className="font-semibold text-foreground">
              {filledRequirements}/{totalRequirements} filled
            </span>
          </div>
          {workflowState?.primary_data && workflowState.primary_data.length > 0 && (
            <button
              type="button"
              onClick={onToggleOpen}
              className="text-xs text-muted-foreground hover:text-foreground flex items-center gap-1 font-medium cursor-pointer p-1"
            >
              <span>Collapse</span>
              <ChevronUp className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Submission Error Banner */}
      {submissionError && (
        <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-xs text-rose-800 dark:text-rose-300 flex items-start justify-between gap-3 animate-in fade-in">
          <div className="space-y-1">
            <span className="font-bold flex items-center gap-1.5 text-rose-700 dark:text-rose-400">
              <ShieldAlert className="w-4 h-4" />
              Submission Error
            </span>
            <p className="text-[11px] leading-relaxed">{submissionError}</p>
          </div>
          <button
            type="button"
            onClick={onSubmit}
            disabled={loading}
            className="px-3 py-1.5 bg-rose-600 text-white rounded-lg text-xs font-semibold hover:bg-rose-700 shrink-0 cursor-pointer disabled:opacity-50"
          >
            Retry
          </button>
        </div>
      )}

      {/* 3 Precedence Modes */}
      <DataPrecedenceCards
        value={dataStrategy}
        onChange={onDataStrategyChange}
        disabled={loading}
      />

      {/* Grouped Stages Accordion */}
      <div className="space-y-4">
        {stages.map((stage: any, stageIdx: number) => {
          const isCollapsed = collapsedStages[stage.id] || false;
          const reqs = stage.required_activity_data || [];
          const stageFilled = reqs.filter((r: any) => quantities[r.id] && quantities[r.id].trim() !== "").length;

          return (
            <div
              key={stage.id}
              className="rounded-xl border border-border/70 bg-muted/20 overflow-hidden transition-all"
            >
              {/* Stage Header */}
              <button
                type="button"
                onClick={() => toggleStage(stage.id)}
                className="w-full px-4 py-3 bg-muted/40 hover:bg-muted/60 transition-colors flex items-center justify-between cursor-pointer text-left"
              >
                <div className="flex items-center gap-2.5 min-w-0 flex-1">
                  <span className="w-6 h-6 rounded-md bg-primary/20 text-primary flex items-center justify-center text-xs font-bold shrink-0">
                    {stageIdx + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <h3 className="font-semibold text-xs text-foreground flex items-center gap-1.5 flex-wrap">
                      <span className="truncate">{stage.name}</span>
                      <span className="text-[11px] font-normal text-muted-foreground shrink-0">
                        ({reqs.length} {reqs.length === 1 ? "activity" : "activities"})
                      </span>
                    </h3>
                  </div>
                </div>

                <div className="flex items-center gap-2 sm:gap-3 shrink-0 ml-2">
                  <span
                    className={cn(
                      "text-[10px] font-semibold px-2 py-0.5 rounded-full",
                      stageFilled === reqs.length && reqs.length > 0
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                        : stageFilled > 0
                        ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                        : "bg-muted text-muted-foreground"
                    )}
                  >
                    {stageFilled}/{reqs.length} entered
                  </span>
                  {isCollapsed ? (
                    <ChevronDown className="w-4 h-4 text-muted-foreground" />
                  ) : (
                    <ChevronUp className="w-4 h-4 text-muted-foreground" />
                  )}
                </div>
              </button>

              {/* Stage Body */}
              {!isCollapsed && (
                <div className="p-3.5 space-y-3">
                  {reqs.map((req: any) => {
                    const reqId = req.id;
                    const clar = clarifications[reqId] || {};
                    const isAdvExpanded = expandedAdvanced[reqId] || false;
                    const currentUnit = units[reqId] || req.unit;
                    const val = quantities[reqId] || "";
                    const hasValue = val.trim() !== "";

                    const unitOptions: DropdownOption[] = (req.allowed_values && req.allowed_values.length > 0)
                      ? req.allowed_values.map((u: string) => ({ value: u, label: u }))
                      : [{ value: req.unit, label: req.unit }];

                    const isMat = isMaterialReq(req.label);
                    const isTrans = isTransportReq(req.label);
                    const isPlastic = req.label.toLowerCase().includes("plastic");

                    return (
                      <div
                        key={reqId}
                        className={cn(
                          "p-3 rounded-xl border bg-background transition-all shadow-2xs space-y-2.5",
                          hasValue ? "border-border/80" : "border-border/50"
                        )}
                      >
                        {/* Top Row: Label, Status badge, Advanced toggle */}
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-xs text-foreground">
                              {req.label}
                            </span>
                            {hasValue ? (
                              <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-1.5 py-0.5 rounded-sm bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                                <CheckCircle2 className="w-2.5 h-2.5" />
                                Ready
                              </span>
                            ) : (
                              <span className="text-[10px] font-medium px-1.5 py-0.5 rounded-sm bg-muted text-muted-foreground">
                                Required
                              </span>
                            )}
                          </div>

                          <button
                            type="button"
                            onClick={() => toggleAdvanced(reqId)}
                            className="text-[11px] text-primary hover:underline flex items-center gap-1 cursor-pointer font-medium"
                          >
                            <SlidersHorizontal className="w-3 h-3" />
                            <span>Advanced data</span>
                            {isAdvExpanded ? (
                              <ChevronUp className="w-3 h-3" />
                            ) : (
                              <ChevronDown className="w-3 h-3" />
                            )}
                          </button>
                        </div>

                        {/* Input Row: Quantity & Unit */}
                        <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-center">
                          <div className="sm:col-span-6 flex gap-2">
                            <div className="relative flex-1">
                              <input
                                type="number"
                                min="0"
                                step="any"
                                placeholder="Enter quantity..."
                                value={val}
                                onChange={(e) => onQuantityChange(reqId, e.target.value)}
                                className="w-full bg-background border border-border focus:border-primary rounded-lg px-3 py-1.5 text-base sm:text-xs text-foreground focus:outline-none"
                                id={`input-qty-${reqId}`}
                              />
                            </div>
                            <div className="w-24 sm:w-28 shrink-0">
                              <SelectDropdown
                                id={`input-unit-${reqId}`}
                                value={currentUnit}
                                onChange={(newUnit) => onUnitChange(reqId, newUnit)}
                                options={unitOptions}
                              />
                            </div>
                          </div>

                          {/* Inline helper/hint */}
                          <div className="sm:col-span-6 text-[11px] text-muted-foreground">
                            {hasValue ? (
                              <span>Recorded as {val} {currentUnit}</span>
                            ) : (
                              <span>Please enter physical quantity consumed or produced</span>
                            )}
                          </div>
                        </div>

                        {/* Expandable Advanced Section */}
                        {isAdvExpanded && (
                          <div className="mt-2.5 p-3 rounded-lg bg-muted/40 border border-border/60 space-y-3 animate-in fade-in duration-150">
                            <div className="flex items-center justify-between border-b border-border/40 pb-1.5">
                              <span className="text-xs font-semibold text-foreground flex items-center gap-1.5">
                                <Database className="w-3.5 h-3.5 text-primary" />
                                <span>Supplier Factor & Primary Provenance (Optional)</span>
                              </span>
                              <span className="text-[10px] text-muted-foreground">
                                Overrides secondary benchmark
                              </span>
                            </div>

                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                              {/* Supplier EF */}
                              <div>
                                <label className="text-[11px] font-medium text-foreground block mb-0.5">
                                  Supplier Emission Factor (kg CO2e / {currentUnit})
                                </label>
                                <input
                                  type="number"
                                  step="0.0001"
                                  placeholder="e.g. 2.85"
                                  value={clar.efValue || ""}
                                  onChange={(e) => onClarificationChange(reqId, "efValue", e.target.value)}
                                  className="w-full bg-background border border-border rounded-lg px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:border-primary"
                                />
                                <span className="text-[10px] text-muted-foreground mt-0.5 block">
                                  Direct factor from supplier EPD or verified product datasheet.
                                </span>
                              </div>

                              {/* Direct Measured Emissions */}
                              <div>
                                <label className="text-[11px] font-medium text-foreground block mb-0.5">
                                  Direct Measured Emissions (Total kg CO2e)
                                </label>
                                <input
                                  type="number"
                                  step="0.01"
                                  placeholder="e.g. 14.2"
                                  value={clar.directEmissions || ""}
                                  onChange={(e) => onClarificationChange(reqId, "directEmissions", e.target.value)}
                                  className="w-full bg-background border border-border rounded-lg px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:border-primary"
                                />
                                <span className="text-[10px] text-muted-foreground mt-0.5 block">
                                  Direct Scope 1 emissions measured at your facility for this item.
                                </span>
                              </div>

                              {/* Data Provenance */}
                              <div className="sm:col-span-2">
                                <label className="text-[11px] font-medium text-foreground block mb-0.5">
                                  Data Provenance / EPD Reference
                                </label>
                                <input
                                  type="text"
                                  placeholder="e.g. Supplier EPD (ISO 14025), verified by third party 2024"
                                  value={clar.provenance || ""}
                                  onChange={(e) => onClarificationChange(reqId, "provenance", e.target.value)}
                                  className="w-full bg-background border border-border rounded-lg px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:border-primary"
                                />
                                <span className="text-[10px] text-muted-foreground mt-0.5 block">
                                  Audit verification trail and citation for carbon accounting compliance.
                                </span>
                              </div>

                              {/* Material Origin selector */}
                              {isMat && (
                                <div>
                                  <label className="text-[11px] font-medium text-foreground block mb-0.5">
                                    Material Origin
                                  </label>
                                  <SelectDropdown
                                    value={clar.origin || ""}
                                    onChange={(val) => onClarificationChange(reqId, "origin", val)}
                                    options={ORIGIN_OPTIONS}
                                    placeholder="Origin: Unspecified"
                                  />
                                  <span className="text-[10px] text-muted-foreground mt-0.5 block">
                                    Virgin raw ore vs recycled closed-loop content.
                                  </span>
                                </div>
                              )}

                              {/* Transport Mode selector */}
                              {isTrans && (
                                <div>
                                  <label className="text-[11px] font-medium text-foreground block mb-0.5">
                                    Transport Mode
                                  </label>
                                  <SelectDropdown
                                    value={clar.mode || ""}
                                    onChange={(val) => onClarificationChange(reqId, "mode", val)}
                                    options={TRANSPORT_OPTIONS}
                                    placeholder="Mode: Unspecified"
                                  />
                                  <span className="text-[10px] text-muted-foreground mt-0.5 block">
                                    Freight vehicle category for transport calculation.
                                  </span>
                                </div>
                              )}

                              {/* Polymer Form if plastic */}
                              {isPlastic && (
                                <div>
                                  <label className="text-[11px] font-medium text-foreground block mb-0.5">
                                    Resin / Polymer Form
                                  </label>
                                  <SelectDropdown
                                    value={clar.productForm || ""}
                                    onChange={(val) => onClarificationChange(reqId, "productForm", val)}
                                    options={RESIN_OPTIONS}
                                    placeholder="Resin: Any"
                                  />
                                  <span className="text-[10px] text-muted-foreground mt-0.5 block">
                                    Specific polymer type (HDPE, PET, PVC).
                                  </span>
                                </div>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Primary Action Button */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-4 border-t border-border">
        <div className="text-xs text-muted-foreground">
          Strategy: <strong className="text-foreground uppercase">{dataStrategy}</strong> &bull;{" "}
          <span>{filledRequirements} of {totalRequirements} activities entered</span>
        </div>

        <button
          type="button"
          onClick={onSubmit}
          disabled={loading || filledRequirements === 0}
          className="px-6 py-2.5 bg-primary text-primary-foreground rounded-xl hover:bg-primary/90 disabled:opacity-50 transition-all flex items-center justify-center text-xs font-semibold cursor-pointer shadow-sm hover:shadow"
        >
          {loading ? (
            <span className="flex items-center gap-2">
              <span className="w-3.5 h-3.5 rounded-full border-2 border-white/30 border-t-white animate-spin" />
              Processing Activity Data...
            </span>
          ) : (
            <span className="flex items-center gap-1.5">
              <Calculator className="w-3.5 h-3.5" />
              Submit Activity Data & Match Factors
            </span>
          )}
        </button>
      </div>
    </div>
  );
});
