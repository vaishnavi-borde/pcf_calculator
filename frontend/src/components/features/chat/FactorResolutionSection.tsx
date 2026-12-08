"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  HelpCircle,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  SlidersHorizontal,
  Info,
  ShieldAlert,
  ArrowRight,
  Database,
  Calculator,
  Search,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { SelectDropdown, DropdownOption } from "./SelectDropdown";
import { DataStrategy } from "./DataPrecedenceCards";
import { ActivityClarification } from "./ActivityDataSection";

interface FactorResolutionSectionProps {
  workflowState: any;
  clarifications: Record<string, ActivityClarification>;
  onClarificationChange: (reqId: string, field: keyof ActivityClarification, val: string) => void;
  dataStrategy: DataStrategy;
  onDataStrategyChange: (mode: DataStrategy) => void;
  onRecalculate: () => void;
  onJumpToActivities?: () => void;
  loading: boolean;
}

const ORIGIN_OPTIONS: DropdownOption[] = [
  { value: "", label: "Origin: Unspecified" },
  { value: "primary", label: "Virgin / Primary Material" },
  { value: "recycled", label: "Recycled / Closed-Loop Content" },
];

const TRANSPORT_OPTIONS: DropdownOption[] = [
  { value: "", label: "Mode: Unspecified" },
  { value: "Diesel Van", label: "Light Commercial Van (Class I/II)" },
  { value: "HGV", label: "Heavy Goods Vehicle (Rigid/Articulated)" },
  { value: "Rail", label: "Freight Rail" },
  { value: "Air", label: "Air Freight" },
];

const getSourceBadge = (item: any) => {
  const origin = item.factor_origin || "";
  const source = item.factor_source || "";
  const sourceClassification = item.source_classification || "";

  if (origin === "PRIMARY_SUPPLIER" || sourceClassification === "PRIMARY" || source.includes("PRIMARY") || source.includes("Supplier") || source.includes("Measured")) {
    return {
      label: "Primary Supplier Factor",
      className: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border border-emerald-500/30",
      type: "PRIMARY_SUPPLIER"
    };
  }
  if (origin === "AI_ESTIMATED" || item.source_type === "AI_ESTIMATED" || source.includes("AI Proxy") || item.estimation_method?.includes("GEMINI")) {
    return {
      label: "AI Proxy (Estimated)",
      className: "bg-purple-500/10 text-purple-600 dark:text-purple-300 border border-purple-500/30",
      type: "AI_ESTIMATED"
    };
  }
  if (origin === "BENCHMARK_PROXY" || item.source_type === "BENCHMARK_PROXY" || source.includes("Benchmark Proxy") || item.is_proxy) {
    return {
      label: "Benchmark Proxy",
      className: "bg-sky-500/10 text-sky-600 dark:text-sky-300 border border-sky-500/30",
      type: "BENCHMARK_PROXY"
    };
  }
  if (origin === "STAGED_DATASET" || item.status === "MATCHED") {
    return {
      label: "Validated Benchmark",
      className: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20",
      type: "STAGED_DATASET"
    };
  }
  return {
    label: "Factor Unavailable",
    className: "bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20",
    type: "UNRESOLVED"
  };
};

export const FactorResolutionSection: React.FC<FactorResolutionSectionProps> = React.memo(({
  workflowState,
  clarifications,
  onClarificationChange,
  dataStrategy,
  onDataStrategyChange,
  onRecalculate,
  onJumpToActivities,
  loading,
}) => {
  const [expandedDetails, setExpandedDetails] = useState<Record<string, boolean>>({});
  const [filter, setFilter] = useState<"all" | "review" | "unavailable" | "matched">("all");

  const toggleDetails = (reqId: string) => {
    setExpandedDetails((prev) => ({ ...prev, [reqId]: !prev[reqId] }));
  };

  const summary: any[] = workflowState?.activity_summary || [];

  // Compute ACTUAL counts dynamically from current response data (Never hardcoded)
  const missingQtyCount = summary.filter((item) => {
    return item.quantity === null || item.quantity === undefined || !item.primary_quantity_accepted;
  }).length;

  const matchedCount = summary.filter((item) => {
    const hasQty = item.quantity !== null && item.quantity !== undefined;
    return (item.status === "MATCHED" || item.status === "RESOLVED") && hasQty;
  }).length;

  const reviewCount = summary.filter((item) => {
    return item.status === "REVIEW_REQUIRED";
  }).length;

  const needsFactorCount = summary.filter((item) => {
    return item.status === "NEEDS_FACTOR";
  }).length;

  const totalActivities = summary.length;
  const isAllResolved = totalActivities > 0 && matchedCount === totalActivities && reviewCount === 0 && needsFactorCount === 0 && missingQtyCount === 0;

  // Filter items
  const filteredSummary = summary.filter((item) => {
    const isMissingQty = item.quantity === null || item.quantity === undefined || !item.primary_quantity_accepted;
    if (filter === "review") return item.status === "REVIEW_REQUIRED";
    if (filter === "unavailable") return item.status === "NEEDS_FACTOR";
    if (filter === "matched") return (item.status === "MATCHED" || item.status === "RESOLVED") && !isMissingQty;
    return true;
  });

  return (
    <div className="bg-card border border-border rounded-2xl shadow-xs p-3.5 sm:p-6 max-w-4xl mx-auto space-y-5 sm:space-y-6 animate-in fade-in duration-200">
      {/* Section Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-border">
        <div>
          <h2 className="text-base font-bold text-foreground flex items-center gap-2">
            <Search className="w-4 h-4 text-primary" />
            <span>3. Resolve Emission Factors</span>
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Verify emission factor compatibility for each activity before performing calculation.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs text-muted-foreground">Mode:</span>
          <span className="px-2.5 py-1 rounded-full bg-primary/10 text-primary text-xs font-semibold uppercase tracking-wider">
            {dataStrategy}
          </span>
        </div>
      </div>

      {/* Actual Calculated Counts at Top */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {/* Factors Found */}
        <button
          type="button"
          onClick={() => setFilter(filter === "matched" ? "all" : "matched")}
          className={cn(
            "p-3 rounded-xl border text-left transition-all cursor-pointer",
            filter === "matched"
              ? "bg-emerald-500/10 border-emerald-500 ring-1 ring-emerald-500/40"
              : "bg-muted/30 border-border/70 hover:bg-muted/50"
          )}
        >
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-muted-foreground">Factors Found</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="text-xl font-bold text-emerald-600 dark:text-emerald-400 mt-1">
            {matchedCount}
          </div>
          <div className="text-[10px] text-muted-foreground mt-0.5">
            Ready for calculation
          </div>
        </button>

        {/* Review Needed */}
        <button
          type="button"
          onClick={() => setFilter(filter === "review" ? "all" : "review")}
          className={cn(
            "p-3 rounded-xl border text-left transition-all cursor-pointer",
            filter === "review"
              ? "bg-amber-500/10 border-amber-500 ring-1 ring-amber-500/40"
              : "bg-muted/30 border-border/70 hover:bg-muted/50"
          )}
        >
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-muted-foreground">Review Needed</span>
            <AlertTriangle className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-xl font-bold text-amber-600 dark:text-amber-400 mt-1">
            {reviewCount}
          </div>
          <div className="text-[10px] text-muted-foreground mt-0.5">
            Select candidate variant
          </div>
        </button>

        {/* Factors Unavailable */}
        <button
          type="button"
          onClick={() => setFilter(filter === "unavailable" ? "all" : "unavailable")}
          className={cn(
            "p-3 rounded-xl border text-left transition-all cursor-pointer",
            filter === "unavailable"
              ? "bg-rose-500/10 border-rose-500 ring-1 ring-rose-500/40"
              : "bg-muted/30 border-border/70 hover:bg-muted/50"
          )}
        >
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-muted-foreground">Unavailable</span>
            <XCircle className="w-4 h-4 text-rose-500" />
          </div>
          <div className="text-xl font-bold text-rose-600 dark:text-rose-400 mt-1">
            {needsFactorCount}
          </div>
          <div className="text-[10px] text-muted-foreground mt-0.5">
            Supplier EF required
          </div>
        </button>

        {/* Missing Quantities */}
        <div className="p-3 rounded-xl border border-border/70 bg-muted/30 text-left">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-muted-foreground">Quantity Required</span>
            <HelpCircle className="w-4 h-4 text-orange-500" />
          </div>
          <div className="text-xl font-bold text-orange-600 dark:text-orange-400 mt-1">
            {missingQtyCount}
          </div>
          <div className="text-[10px] text-muted-foreground mt-0.5">
            {missingQtyCount > 0 ? "Fill in Step 2" : "All quantities provided"}
          </div>
        </div>
      </div>

      {/* Active Filter pill banner */}
      {filter !== "all" && (
        <div className="flex items-center justify-between text-xs px-3 py-1.5 rounded-lg bg-muted border border-border">
          <span className="text-muted-foreground">
            Showing only <strong className="text-foreground">{filter}</strong> items ({filteredSummary.length})
          </span>
          <button
            type="button"
            onClick={() => setFilter("all")}
            className="text-primary hover:underline font-semibold cursor-pointer text-xs"
          >
            Show All
          </button>
        </div>
      )}

      {/* Responsive Activity Cards (Replacing wide horizontal table) */}
      <div className="space-y-3.5">
        {filteredSummary.length === 0 ? (
          <div className="p-8 text-center rounded-xl border border-dashed border-border bg-muted/20 text-muted-foreground text-xs">
            No activity items match the current filter.
          </div>
        ) : (
          filteredSummary.map((item: any, idx: number) => {
            const reqId = item.requirement_id || `act-${idx}`;
            const clar = clarifications[reqId] || {};
            const isMissingQty = item.quantity === null || item.quantity === undefined || !item.primary_quantity_accepted;
            const isMatched = (item.status === "MATCHED" || item.status === "RESOLVED") && !isMissingQty;
            const isReview = item.status === "REVIEW_REQUIRED";
            const isUnavailable = item.status === "NEEDS_FACTOR";

            const hasCandidates = item.candidates && item.candidates.length > 0;
            const isDetailsOpen = expandedDetails[reqId] || false;

            const isMaterial = (item.activity_name || "").toLowerCase().includes("steel") ||
              (item.activity_name || "").toLowerCase().includes("copper") ||
              (item.activity_name || "").toLowerCase().includes("plastic") ||
              (item.activity_name || "").toLowerCase().includes("wood");

            const isTransport = (item.activity_name || "").toLowerCase().includes("transport") ||
              (item.activity_name || "").toLowerCase().includes("freight") ||
              (item.activity_name || "").toLowerCase().includes("delivery");

            return (
              <div
                key={reqId}
                className={cn(
                  "p-4 rounded-xl border bg-background transition-all shadow-2xs space-y-3",
                  isMatched && "border-emerald-500/30",
                  isReview && "border-amber-500/40 ring-1 ring-amber-500/20",
                  isUnavailable && "border-rose-500/40 ring-1 ring-rose-500/20",
                  isMissingQty && "border-orange-500/40"
                )}
              >
                {/* Header: Name, Stage badge, Quantity pill, Friendly Status Badge */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="font-semibold text-sm text-foreground">
                        {item.activity_name}
                      </h3>
                      <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-muted text-muted-foreground">
                        {item.lifecycle_stage}
                      </span>
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-muted/60 text-foreground border border-border/60">
                        {item.quantity !== null && item.quantity !== undefined
                          ? `${item.quantity} ${item.unit}`
                          : `Missing qty (${item.unit})`}
                      </span>
                    </div>
                  </div>

                  {/* Friendly Status Badge */}
                  <div>
                    {isMissingQty ? (
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-orange-100 text-orange-800 dark:bg-orange-950 dark:text-orange-300">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        Quantity required
                      </span>
                    ) : isMatched ? (
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        {item.is_proxy ? "Proxy Resolved" : "Factor Found"}
                      </span>
                    ) : isReview ? (
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        Review needed
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300">
                        <XCircle className="w-3.5 h-3.5" />
                        Factor unavailable
                      </span>
                    )}
                  </div>
                </div>

                {/* Body: Action & Details tailored to status */}

                {/* 1. Missing Quantity Case */}
                {isMissingQty && (
                  <div className="p-3 rounded-lg bg-orange-500/10 border border-orange-500/30 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-orange-700 dark:text-orange-400">
                        Activity quantity required:
                      </span>{" "}
                      <span className="text-muted-foreground">
                        Please provide the physical amount consumed in Step 2 to enable factor matching.
                      </span>
                    </div>
                    {onJumpToActivities && (
                      <button
                        type="button"
                        onClick={onJumpToActivities}
                        className="text-xs font-semibold text-primary hover:underline cursor-pointer shrink-0"
                      >
                        Edit in Step 2 &rarr;
                      </button>
                    )}
                  </div>
                )}

                {/* 2. Matched Factor Case */}
                {isMatched && (() => {
                  const badge = getSourceBadge(item);
                  return (
                    <div className="space-y-2 bg-muted/20 p-3 rounded-lg border border-border/50 text-xs">
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                        <div className="space-y-0.5">
                          <div className="text-muted-foreground flex items-center gap-2 flex-wrap">
                            <span>Selected factor:</span>
                            <span className="font-bold text-foreground">
                              {item.factor_value} {item.factor_unit || `kg CO2e / ${item.unit}`}
                            </span>
                            <span className={cn("px-2 py-0.5 rounded-full text-[10px] font-semibold", badge.className)}>
                              {badge.label}
                            </span>
                          </div>
                          <div className="text-[11px] text-muted-foreground">
                            Source dataset: <span className="font-semibold text-foreground">{item.factor_source || "Validated Benchmark"}</span>
                          </div>
                        </div>

                        <button
                          type="button"
                          onClick={() => toggleDetails(reqId)}
                          className="text-[11px] text-primary hover:underline flex items-center gap-1 cursor-pointer font-medium self-start sm:self-auto shrink-0"
                        >
                          <span>{isDetailsOpen ? "Hide audit trail" : "Audit trail"}</span>
                          {isDetailsOpen ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                        </button>
                      </div>

                      {/* Explicit Proxy Assumption Banner if proxy */}
                      {item.is_proxy && (
                        <div className="p-2.5 rounded-md bg-purple-500/5 border border-purple-500/20 text-[11px] space-y-1">
                          <div className="flex items-center justify-between font-semibold text-purple-700 dark:text-purple-300">
                            <span>Proxy Rationale & Modeling Assumptions</span>
                            <span className="px-1.5 py-0.5 rounded text-[10px] bg-purple-500/10 uppercase tracking-wider">
                              Confidence: {item.uncertainty_confidence || "MEDIUM"}
                            </span>
                          </div>
                          <p className="text-muted-foreground leading-relaxed">
                            {item.reason}
                          </p>
                          {item.assumptions && Array.isArray(item.assumptions) && item.assumptions.length > 0 && (
                            <ul className="list-disc list-inside text-muted-foreground pt-0.5 space-y-0.5">
                              {item.assumptions.map((asm: string, aIdx: number) => (
                                <li key={aIdx}>{asm}</li>
                              ))}
                            </ul>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })()}

                {/* 3. Review Needed Case */}
                {isReview && (
                  <div className="space-y-3 text-xs bg-amber-500/5 p-3.5 rounded-lg border border-amber-500/30">
                    <div>
                      <span className="font-semibold text-amber-800 dark:text-amber-300">
                        Why review is needed:
                      </span>{" "}
                      <span className="text-muted-foreground leading-relaxed">
                        {item.action_needed || item.reason || "Multiple benchmark factors match this activity. Select the candidate that matches your specification:"}
                      </span>
                    </div>

                    {/* Quick Clarification Selectors if Origin/Transport ambiguity */}
                    {isMaterial && (
                      <div className="max-w-xs">
                        <label className="text-[11px] font-semibold text-foreground block mb-1">
                          Specify Material Origin:
                        </label>
                        <SelectDropdown
                          value={clar.origin || ""}
                          onChange={(val) => onClarificationChange(reqId, "origin", val)}
                          options={ORIGIN_OPTIONS}
                          placeholder="Select Virgin vs Recycled..."
                        />
                      </div>
                    )}

                    {isTransport && (
                      <div className="max-w-xs">
                        <label className="text-[11px] font-semibold text-foreground block mb-1">
                          Specify Vehicle Transport Mode:
                        </label>
                        <SelectDropdown
                          value={clar.mode || ""}
                          onChange={(val) => onClarificationChange(reqId, "mode", val)}
                          options={TRANSPORT_OPTIONS}
                          placeholder="Select Vehicle Mode..."
                        />
                      </div>
                    )}

                    {/* Candidate Cards Grid */}
                    {hasCandidates && (
                      <div className="space-y-2 pt-1">
                        <div className="text-[11px] font-semibold text-foreground">
                          Available candidate emission factors:
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          {item.candidates.map((c: any) => {
                            const isSelected = clar.efId === c.id;

                            return (
                              <button
                                key={c.id}
                                type="button"
                                onClick={() => onClarificationChange(reqId, "efId", c.id)}
                                className={cn(
                                  "p-2.5 rounded-lg border text-left transition-all cursor-pointer flex flex-col justify-between",
                                  isSelected
                                    ? "bg-primary text-primary-foreground border-primary shadow-xs"
                                    : "bg-background border-border hover:border-primary/50 text-foreground"
                                )}
                              >
                                <div>
                                  <div className="font-semibold text-xs leading-tight line-clamp-2">
                                    {c.name}
                                  </div>
                                  <div className={cn("text-[11px] font-mono mt-1", isSelected ? "text-primary-foreground/90" : "text-muted-foreground")}>
                                    {c.value} {c.unit}
                                  </div>
                                  <div className={cn("text-[10px] mt-0.5", isSelected ? "text-primary-foreground/80" : "text-muted-foreground")}>
                                    Source: {c.dataset || "Staged Benchmark"} &bull; Score: {Math.round((c.score || 0) * 100)}%
                                  </div>
                                </div>

                                <div className="mt-2 pt-1 border-t border-border/30 flex items-center justify-between text-[10px]">
                                  <span className="font-semibold">
                                    {isSelected ? "Selected Candidate" : "Click to select"}
                                  </span>
                                  {isSelected && <CheckCircle2 className="w-3.5 h-3.5" />}
                                </div>
                              </button>
                            );
                          })}
                        </div>
                        {clar.efId && (
                          <div className="pt-2 flex justify-end">
                            <button
                              type="button"
                              onClick={onRecalculate}
                              disabled={loading}
                              className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer shadow-xs transition-all"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              <span>Apply Selected Candidate & Recalculate</span>
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {/* 4. Unavailable Factor Case */}
                {isUnavailable && (
                  <div className="space-y-3 text-xs bg-rose-500/5 p-3.5 rounded-lg border border-rose-500/30">
                    <div>
                      <span className="font-semibold text-rose-800 dark:text-rose-300">
                        Reason:
                      </span>{" "}
                      <span className="text-muted-foreground leading-relaxed">
                        {item.reason || "No compatible factor was found matching this activity in staged datasets."}
                      </span>
                    </div>

                    <div className="text-[11px] text-muted-foreground">
                      <strong>Recommended Action:</strong> Provide a supplier emission factor from an EPD or certificate below, or switch to Secondary mode:
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                      <div>
                        <label className="text-[10px] font-medium text-foreground block mb-0.5">
                          Supplier Emission Factor (kg CO2e / {item.unit})
                        </label>
                        <input
                          type="number"
                          step="0.0001"
                          placeholder="e.g. 1.84"
                          value={clar.efValue || ""}
                          onChange={(e) => onClarificationChange(reqId, "efValue", e.target.value)}
                          className="w-full bg-background border border-border rounded-lg px-2.5 py-1.5 text-base sm:text-xs text-foreground focus:outline-none focus:border-primary"
                        />
                      </div>

                      <div>
                        <label className="text-[10px] font-medium text-foreground block mb-0.5">
                          Data Provenance / EPD Reference
                        </label>
                        <input
                          type="text"
                          placeholder="e.g. Supplier EPD (ISO 14025), 2024"
                          value={clar.provenance || ""}
                          onChange={(e) => onClarificationChange(reqId, "provenance", e.target.value)}
                          className="w-full bg-background border border-border rounded-lg px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:border-primary"
                        />
                      </div>
                    </div>
                  </div>
                )}

                {/* Collapsible Technical Details Section */}
                {isDetailsOpen && (
                  <div className="p-3.5 rounded-lg bg-muted/40 border border-border/60 text-[11px] space-y-2 animate-in fade-in duration-150">
                    <div className="font-semibold text-foreground flex items-center justify-between mb-1">
                      <div className="flex items-center gap-1.5">
                        <Info className="w-3.5 h-3.5 text-primary" />
                        <span>Technical Details & Audit Trail</span>
                      </div>
                      <span className="text-[10px] text-muted-foreground font-mono">
                        ID: {item.requirement_id}
                      </span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1.5 text-muted-foreground">
                      <div><strong className="text-foreground">Backend Status:</strong> {item.status}</div>
                      <div><strong className="text-foreground">Factor ID:</strong> {item.factor_id || clar.efId || "None"}</div>
                      <div><strong className="text-foreground">Factor Origin:</strong> {item.factor_origin || (item.is_proxy ? "BENCHMARK_PROXY" : "STAGED_DATASET")}</div>
                      <div><strong className="text-foreground">Source Dataset:</strong> {item.source_dataset || item.factor_source || "Staged Dataset"}</div>
                      <div><strong className="text-foreground">Source Reference:</strong> {item.source_reference || "-"}</div>
                      <div><strong className="text-foreground">Geographic Fit:</strong> {item.geographic_applicability || "-"}</div>
                      <div><strong className="text-foreground">Gas Basis:</strong> {item.gas_basis || "CO2e (100-year GWP)"}</div>
                      <div><strong className="text-foreground">Eligibility:</strong> {item.calculation_eligibility || (item.status === "MATCHED" ? "VALIDATED" : "PROVISIONAL")}</div>
                      <div><strong className="text-foreground">Estimation Method:</strong> {item.estimation_method || "Direct Staged Benchmark"}</div>
                      <div><strong className="text-foreground">Confidence:</strong> {item.confidence || item.uncertainty_confidence || (item.status === "MATCHED" ? "HIGH" : "MEDIUM")}</div>
                      <div className="sm:col-span-2 pt-0.5 border-t border-border/40">
                        <strong className="text-foreground">Evidence & Audit Notes:</strong> {item.reason || "Matched against staged benchmark dataset."}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      {/* Embedded Strategy Selector & Primary Recalculate Action */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-4 border-t border-border">
        <div className="flex items-center gap-2 min-w-0">
          <span className="text-xs text-muted-foreground font-medium shrink-0">Strategy:</span>
          <div className="flex-1 min-w-0 sm:w-56 sm:flex-none">
            <SelectDropdown
              value={dataStrategy}
              onChange={(val) => onDataStrategyChange(val as DataStrategy)}
              options={[
                { value: "combination", label: "Combination (Staged)", description: "Your data first, fill gaps with benchmarks" },
                { value: "manual", label: "Manual Primary Only", description: "Validated supplier factors required" },
                { value: "secondary", label: "Secondary Benchmarks", description: "Staged benchmark factors for all items" },
              ]}
              buttonClassName="py-1 px-2.5 text-xs"
            />
          </div>
        </div>

        <button
          type="button"
          onClick={onRecalculate}
          disabled={loading}
          className={cn(
            "px-6 py-2.5 rounded-xl transition-all flex items-center justify-center text-xs font-semibold cursor-pointer shadow-sm hover:shadow",
            isAllResolved
              ? "bg-emerald-600 text-white hover:bg-emerald-700"
              : "bg-primary text-primary-foreground hover:bg-primary/90"
          )}
        >
          {loading ? (
            <span className="flex items-center gap-2">
              <span className="w-3.5 h-3.5 rounded-full border-2 border-white/30 border-t-white animate-spin" />
              Re-evaluating Factors...
            </span>
          ) : isAllResolved ? (
            <span className="flex items-center gap-1.5">
              <Calculator className="w-3.5 h-3.5" />
              Calculate PCF
            </span>
          ) : (
            <span className="flex items-center gap-1.5">
              <RefreshCw className="w-3.5 h-3.5" />
              Update Factors & Recalculate PCF
            </span>
          )}
        </button>
      </div>
    </div>
  );
});
