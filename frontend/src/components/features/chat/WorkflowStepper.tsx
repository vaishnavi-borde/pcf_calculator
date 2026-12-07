"use client";

import React from "react";
import { CheckCircle2, Circle, AlertCircle, Sparkles, Layers, Search, BarChart3, ChevronRight, Info } from "lucide-react";
import { cn } from "@/lib/utils";

export type WorkflowStageId = "product" | "activity" | "resolution" | "results";

export interface WorkflowStepperProps {
  currentStage: WorkflowStageId;
  onSelectStage?: (stage: WorkflowStageId) => void;
  workflowState?: any;
  onOpenMobileContext?: () => void;
}

interface StepConfig {
  id: WorkflowStageId;
  label: string;
  mobileLabel: string;
  shortDescription: string;
  icon: React.ElementType;
}

const STEPS: StepConfig[] = [
  {
    id: "product",
    label: "Product Details",
    mobileLabel: "Product",
    shortDescription: "Name, category & system boundary",
    icon: Sparkles,
  },
  {
    id: "activity",
    label: "Activity Data",
    mobileLabel: "Activity",
    shortDescription: "Quantities by lifecycle stage",
    icon: Layers,
  },
  {
    id: "resolution",
    label: "Resolve Missing Data",
    mobileLabel: "Factors",
    shortDescription: "Emission factor verification",
    icon: Search,
  },
  {
    id: "results",
    label: "PCF Results",
    mobileLabel: "Results",
    shortDescription: "Footprint & stage breakdown",
    icon: BarChart3,
  },
];

export const WorkflowStepper: React.FC<WorkflowStepperProps> = ({
  currentStage,
  onSelectStage,
  workflowState,
  onOpenMobileContext,
}) => {
  const status = workflowState?.status;

  // Compute completion states
  const isProductComplete = Boolean(
    workflowState?.product_name &&
    status !== "CLARIFICATION_REQUIRED" &&
    status !== "SET_BOUNDARY"
  );

  const isActivityComplete = Boolean(
    workflowState?.primary_data &&
    workflowState.primary_data.length > 0 &&
    status !== "DATA_COLLECTION" &&
    status !== "SET_BOUNDARY" &&
    status !== "CLARIFICATION_REQUIRED"
  );

  const isResolutionComplete = Boolean(
    status === "CALCULATED" || status === "DEMO_CALCULATED" || status === "VALIDATED_PCF" || status === "PROVISIONAL_PCF"
  );

  const isResultsComplete = Boolean(
    status === "CALCULATED" || status === "DEMO_CALCULATED" || status === "VALIDATED_PCF" || status === "PROVISIONAL_PCF"
  );

  const getStepStatus = (stepId: WorkflowStageId) => {
    switch (stepId) {
      case "product":
        if (isProductComplete) return "complete";
        return currentStage === "product" ? "active" : "pending";
      case "activity":
        if (isActivityComplete) return "complete";
        if (currentStage === "activity") return "active";
        return isProductComplete ? "ready" : "pending";
      case "resolution":
        if (isResolutionComplete) return "complete";
        if (currentStage === "resolution") return "active";
        return isActivityComplete ? "ready" : "pending";
      case "results":
        if (isResultsComplete) return "complete";
        if (currentStage === "results") return "active";
        return "pending";
      default:
        return "pending";
    }
  };

  // Derive contextual guidance banner
  const getGuidance = () => {
    if (!workflowState?.product_name) {
      return {
        title: "Product Definition Required",
        desc: "Describe your product in the message box below to initialize lifecycle requirements.",
        type: "info",
      };
    }

    if (status === "SET_BOUNDARY") {
      return {
        title: "Confirm System Boundary & Functional Unit",
        desc: `Product identified as "${workflowState.product_name}". Select your lifecycle accounting boundary and reference unit below.`,
        type: "action",
      };
    }

    if (status === "DATA_COLLECTION") {
      return {
        title: "Enter Activity Quantities",
        desc: "Provide measured quantities for each applicable lifecycle stage. Supplier factors can be entered under Advanced Data.",
        type: "action",
      };
    }

    if (status === "REVIEW_REQUIRED") {
      const summary = workflowState.activity_summary || [];
      const reviewCount = summary.filter((s: any) => s.status === "REVIEW_REQUIRED").length;
      return {
        title: "Emission Factor Review Required",
        desc: `${reviewCount} activity item${reviewCount > 1 ? "s require" : " requires"} factor selection or variant confirmation before calculating.`,
        type: "warning",
      };
    }

    if (status === "NEEDS_FACTOR") {
      const summary = workflowState.activity_summary || [];
      const needsCount = summary.filter((s: any) => s.status === "NEEDS_FACTOR").length;
      return {
        title: "Emission Factors Unavailable",
        desc: `${needsCount} item${needsCount > 1 ? "s lack" : " lacks"} a compatible staged factor. Provide a supplier factor or switch to Combination mode.`,
        type: "error",
      };
    }

    if (status === "CALCULATED" || status === "VALIDATED_PCF") {
      return {
        title: "Validated PCF Calculation Complete",
        desc: `Total product footprint is ${workflowState.total_co2e?.toFixed(4)} kg CO2e. View stage breakdown and provenance below.`,
        type: "success",
      };
    }

    if (status === "PROVISIONAL_PCF") {
      return {
        title: "Provisional PCF Calculation Complete",
        desc: `Total footprint: ${workflowState.total_co2e?.toFixed(4)} kg CO2e (using proxy benchmarks or AI estimates).`,
        type: "info",
      };
    }

    if (status === "DEMO_CALCULATED") {
      return {
        title: "Demo Calculation Complete",
        desc: `Total footprint: ${workflowState.total_co2e?.toFixed(4)} kg CO2e using test/mock factors. Not a validated PCF.`,
        type: "warning",
      };
    }

    return {
      title: "PCF Calculation Workflow",
      desc: "Follow the 4-stage workflow to establish boundaries, collect data, resolve factors, and calculate your footprint.",
      type: "info",
    };
  };

  const guidance = getGuidance();

  return (
    <div className="w-full bg-card/80 backdrop-blur-md border-b border-border shadow-xs sticky top-0 z-20">
      <div className="max-w-4xl mx-auto px-3 py-2 sm:px-4 sm:py-3">
        {/* Stepper Bar */}
        <nav aria-label="Progress" className="w-full">
          <ol className="grid grid-cols-4 gap-1.5 sm:gap-3">
            {STEPS.map((step, idx) => {
              const stepStatus = getStepStatus(step.id);
              const isActive = currentStage === step.id;
              const isClickable = onSelectStage && (stepStatus === "complete" || stepStatus === "active" || stepStatus === "ready");

              return (
                <li key={step.id} className="min-w-0">
                  <button
                    type="button"
                    onClick={() => isClickable && onSelectStage?.(step.id)}
                    disabled={!isClickable}
                    className={cn(
                      "w-full text-left p-2 sm:p-2.5 rounded-xl border transition-all flex flex-col justify-between h-full relative group",
                      isActive
                        ? "bg-primary/10 border-primary shadow-xs ring-1 ring-primary/30"
                        : stepStatus === "complete"
                        ? "bg-muted/40 border-border/80 hover:border-primary/50 cursor-pointer"
                        : stepStatus === "ready"
                        ? "bg-background border-border/60 hover:border-border cursor-pointer"
                        : "bg-muted/20 border-border/40 opacity-60 cursor-not-allowed"
                    )}
                  >
                    <div className="flex items-center justify-between w-full mb-1">
                      <div className="flex items-center gap-1.5 min-w-0">
                        <span
                          className={cn(
                            "w-4 h-4 sm:w-5 sm:h-5 rounded-md flex items-center justify-center text-[10px] sm:text-[11px] font-bold shrink-0 transition-colors",
                            isActive
                              ? "bg-primary text-primary-foreground"
                              : stepStatus === "complete"
                              ? "bg-emerald-500/20 text-emerald-600 dark:text-emerald-400"
                              : "bg-muted text-muted-foreground"
                          )}
                        >
                          {idx + 1}
                        </span>
                        <span className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground truncate hidden sm:inline">
                          Stage {idx + 1}
                        </span>
                      </div>

                      {stepStatus === "complete" ? (
                        <CheckCircle2 className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-emerald-500 shrink-0" />
                      ) : isActive ? (
                        <span className="w-2 h-2 rounded-full bg-primary animate-pulse shrink-0" />
                      ) : (
                        <Circle className="w-3 h-3 sm:w-3.5 sm:h-3.5 text-muted-foreground/40 shrink-0" />
                      )}
                    </div>

                    <div className="font-semibold text-[11px] sm:text-xs text-foreground truncate">
                      <span className="sm:hidden">{step.mobileLabel}</span>
                      <span className="hidden sm:inline">{step.label}</span>
                    </div>
                    <div className="text-[10px] text-muted-foreground truncate mt-0.5 hidden sm:block">
                      {step.shortDescription}
                    </div>
                  </button>
                </li>
              );
            })}
          </ol>
        </nav>

        {/* Guidance Ribbon */}
        {workflowState?.product_name && (
          <div className="mt-2 pt-2 border-t border-border/60 flex items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2 min-w-0 flex-1">
              <span
                className={cn(
                  "w-2 h-2 rounded-full shrink-0",
                  guidance.type === "success" && "bg-emerald-500",
                  guidance.type === "warning" && "bg-amber-500",
                  guidance.type === "error" && "bg-rose-500",
                  (guidance.type === "action" || guidance.type === "info") && "bg-primary"
                )}
              />
              <span className="font-semibold text-foreground truncate">
                {guidance.title}
              </span>
              <span className="text-muted-foreground truncate hidden md:inline">
                &mdash; {guidance.desc}
              </span>
            </div>

            <div className="flex items-center gap-1.5 sm:gap-2 shrink-0 text-[11px]">
              <span className="text-muted-foreground hidden sm:inline">Product:</span>
              <span className="font-semibold px-2 py-0.5 rounded-md bg-muted text-foreground border border-border/60 truncate max-w-[115px] sm:max-w-[180px]">
                {workflowState.product_name}
              </span>
              {workflowState.functional_unit && (
                <span className="font-mono text-muted-foreground hidden lg:inline">
                  &bull; {workflowState.functional_unit}
                </span>
              )}
              {onOpenMobileContext && (
                <button
                  type="button"
                  onClick={onOpenMobileContext}
                  aria-label="Open context details"
                  className="xl:hidden inline-flex items-center gap-1 px-2 py-1 rounded-md border border-border bg-background hover:bg-muted text-foreground font-medium cursor-pointer transition-colors"
                >
                  <Info className="w-3 h-3 text-primary" />
                  <span>Details</span>
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
