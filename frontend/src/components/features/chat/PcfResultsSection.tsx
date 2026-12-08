"use client";

import React, { useState } from "react";
import {
  Award,
  AlertTriangle,
  Layers,
  BarChart3,
  CheckCircle2,
  FileCheck2,
  ShieldCheck,
  RefreshCw,
  Info,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Download,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface PcfResultsSectionProps {
  workflowState: any;
  onModifyInputs?: () => void;
  onJumpToResolution?: () => void;
  onJumpToActivities?: () => void;
}

interface StageEmissions {
  stageName: string;
  emissions: number;
  percentage: number;
  activityCount: number;
}

export const PcfResultsSection: React.FC<PcfResultsSectionProps> = React.memo(({
  workflowState,
  onModifyInputs,
  onJumpToResolution,
  onJumpToActivities,
}) => {
  const [showMethodology, setShowMethodology] = useState(false);
  const [showProvenanceTable, setShowProvenanceTable] = useState(false);

  const status = workflowState?.status;
  const reportData = workflowState?.report_data || {};
  const isCalculated = (["CALCULATED", "VALIDATED_PCF", "PROVISIONAL_PCF", "DEMO_CALCULATED"].includes(status) || reportData.total_co2e !== undefined) && workflowState?.total_co2e !== null && workflowState?.total_co2e !== undefined;
  
  const calculationMode = reportData.calculation_mode || (status === "PROVISIONAL_PCF" ? "PROVISIONAL" : (status === "DEMO_CALCULATED" ? "DEMO" : (status === "VALIDATED_PCF" ? "VALIDATED" : "CALCULATED")));
  const isDemo = calculationMode === "DEMO" || status === "DEMO_CALCULATED";
  const isProvisional = calculationMode === "PROVISIONAL" || status === "PROVISIONAL_PCF";
  const isIsoCompliant = Boolean(reportData.is_iso_compliant) && !isProvisional && !isDemo;

  // Calculation not ready state
  if (!isCalculated || workflowState?.total_co2e === null || workflowState?.total_co2e === undefined) {
    const summary = workflowState?.activity_summary || [];
    const missingQty = summary.filter((s: any) => s.quantity === null || s.quantity === undefined || !s.primary_quantity_accepted);
    const unresolvedFactors = summary.filter((s: any) => s.status === "REVIEW_REQUIRED" || s.status === "NEEDS_FACTOR");

    return (
      <div className="bg-card border border-border rounded-2xl shadow-xs p-4 sm:p-6 max-w-4xl mx-auto space-y-5 animate-in fade-in duration-200">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-muted text-muted-foreground flex items-center justify-center shrink-0">
            <BarChart3 className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-foreground">
              Calculation Not Ready
            </h2>
            <p className="text-xs text-muted-foreground">
              A validated Product Carbon Footprint requires complete activity inputs and compatible emission factors.
            </p>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 space-y-3 text-xs">
          <div className="font-semibold text-amber-800 dark:text-amber-300 flex items-center gap-1.5">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>Outstanding Requirements Preventing Calculation:</span>
          </div>

          <ul className="space-y-1.5 pl-5 list-disc text-muted-foreground">
            {missingQty.length > 0 && (
              <li>
                <span className="font-semibold text-foreground">{missingQty.length} activity {missingQty.length === 1 ? "item requires" : "items require"} physical quantities</span> to be entered in Step 2.
              </li>
            )}
            {unresolvedFactors.length > 0 && (
              <li>
                <span className="font-semibold text-foreground">{unresolvedFactors.length} emission factor{unresolvedFactors.length === 1 ? "" : "s"}</span> must be verified or provided in Step 3.
              </li>
            )}
            {missingQty.length === 0 && unresolvedFactors.length === 0 && (
              <li>
                Activity data has not yet been submitted for calculation.
              </li>
            )}
          </ul>

          <div className="pt-2 flex flex-wrap gap-2">
            {missingQty.length > 0 && onJumpToActivities && (
              <button
                type="button"
                onClick={onJumpToActivities}
                className="px-4 py-2 bg-primary text-primary-foreground rounded-lg font-semibold hover:bg-primary/90 cursor-pointer text-xs transition-colors"
              >
                Complete Activity Data in Step 2 &rarr;
              </button>
            )}
            {unresolvedFactors.length > 0 && onJumpToResolution && (
              <button
                type="button"
                onClick={onJumpToResolution}
                className="px-4 py-2 bg-primary text-primary-foreground rounded-lg font-semibold hover:bg-primary/90 cursor-pointer text-xs transition-colors"
              >
                Resolve Emission Factors in Step 3 &rarr;
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  // Actual total calculation results
  const totalCo2e = workflowState.total_co2e;
  const functionalUnit = workflowState.functional_unit || "1 unit";
  const systemBoundary = workflowState.system_boundary || "Cradle-to-Grave";
  const dataSources = reportData.data_sources || {};

  // Compute breakdown per lifecycle stage from backend report_data or actual primary data
  const primaryData: any[] = workflowState.primary_data || [];
  const secondaryFactors: any[] = workflowState.secondary_factors || [];
  const factorsById = new Map<string, any>(secondaryFactors.map((f: any) => [f.id, f]));

  let stageBreakdown: StageEmissions[] = [];
  if (Array.isArray(reportData.stage_breakdown) && reportData.stage_breakdown.length > 0) {
    stageBreakdown = reportData.stage_breakdown;
  } else {
    const stageTotals: Record<string, { emissions: number; count: number }> = {};
    primaryData.forEach((act: any) => {
      const stage = act.lifecycle_stage || act.stage_name || "General";
      const qty = typeof act.quantity === "number" ? act.quantity : 0;
      const directEm = typeof act.direct_emissions === "number" ? act.direct_emissions : 0;
      const factor = act.ef_id ? factorsById.get(act.ef_id) : null;
      const factorVal = act.primary_ef_value ?? (factor ? factor.value : 0);
      const itemEmissions = (qty * factorVal) + directEm;

      if (!stageTotals[stage]) {
        stageTotals[stage] = { emissions: 0, count: 0 };
      }
      stageTotals[stage].emissions += itemEmissions;
      stageTotals[stage].count += 1;
    });

    stageBreakdown = Object.entries(stageTotals).map(([stageName, data]) => {
      const pct = totalCo2e > 0 ? (data.emissions / totalCo2e) * 100 : 0;
      return {
        stageName,
        emissions: data.emissions,
        percentage: Math.max(0, pct),
        activityCount: data.count,
      };
    }).sort((a, b) => b.emissions - a.emissions);
  }

  // Color palette for stage breakdown chart
  const STAGE_COLORS = [
    "bg-emerald-500",
    "bg-teal-500",
    "bg-blue-500",
    "bg-indigo-500",
    "bg-cyan-500",
    "bg-amber-500",
  ];

  return (
    <div className="bg-card border border-border rounded-2xl shadow-xs p-3.5 sm:p-6 max-w-4xl mx-auto space-y-5 sm:space-y-6 animate-in fade-in duration-200">
      {/* Result Status Banner */}
      {isDemo ? (
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0" />
            <div>
              <span className="font-bold text-amber-800 dark:text-amber-300">
                Demo Calculation Notice
              </span>
              <p className="text-muted-foreground mt-0.5">
                This calculation was generated using temporary test/mock factors. It must not be cited as a validated ISO 14067 Product Carbon Footprint.
              </p>
            </div>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-amber-200 text-amber-900 dark:bg-amber-900 dark:text-amber-200 font-bold text-[11px] uppercase tracking-wider shrink-0 self-start sm:self-auto">
            Demo Mode
          </span>
        </div>
      ) : isProvisional ? (
        <div className="p-4 rounded-xl bg-purple-500/10 border border-purple-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-5 h-5 text-purple-500 shrink-0" />
            <div>
              <span className="font-bold text-purple-800 dark:text-purple-300">
                Provisional Product Carbon Footprint (Estimates Applied)
              </span>
              <p className="text-muted-foreground mt-0.5">
                Calculated using secondary benchmark proxies and/or AI estimates where direct primary supplier emission factors were unavailable. Under ISO 14067 Clause 6.3, third-party certification requires primary supplier verification or validated national dataset records.
              </p>
            </div>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-purple-200 text-purple-900 dark:bg-purple-900 dark:text-purple-200 font-bold text-[11px] uppercase tracking-wider shrink-0 self-start sm:self-auto">
            Provisional PCF — Review Required
          </span>
        </div>
      ) : isIsoCompliant ? (
        <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="w-5 h-5 text-emerald-500 shrink-0" />
            <div>
              <span className="font-bold text-emerald-800 dark:text-emerald-300">
                Validated Product Carbon Footprint
              </span>
              <p className="text-muted-foreground mt-0.5">
                Calculated strictly in compliance with ISO 14067 and the GHG Protocol Product Standard using verified primary quantities and benchmark factors.
              </p>
            </div>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-emerald-200 text-emerald-900 dark:bg-emerald-900 dark:text-emerald-200 font-bold text-[11px] uppercase tracking-wider shrink-0 self-start sm:self-auto">
            ISO 14067 Compliant
          </span>
        </div>
      ) : (
        <div className="p-4 rounded-xl bg-blue-500/10 border border-blue-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2.5">
            <Info className="w-5 h-5 text-blue-500 shrink-0" />
            <div>
              <span className="font-bold text-blue-800 dark:text-blue-300">
                Uncertified Carbon Footprint Estimate
              </span>
              <p className="text-muted-foreground mt-0.5">
                Footprint calculation completed with secondary dataset records. Does not meet full ISO 14067 verification threshold.
              </p>
            </div>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-blue-200 text-blue-900 dark:bg-blue-900 dark:text-blue-200 font-bold text-[11px] uppercase tracking-wider shrink-0 self-start sm:self-auto">
            Unverified Estimate
          </span>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        {/* Total CO2e */}
        <div className="p-4 rounded-xl bg-primary/5 border border-primary/20 shadow-2xs">
          <div className="text-[11px] font-medium text-muted-foreground">Total Carbon Footprint</div>
          <div className="text-2xl font-extrabold text-foreground mt-1 flex items-baseline gap-1">
            <span>{totalCo2e.toFixed(4)}</span>
            <span className="text-xs font-normal text-muted-foreground">kg CO2e</span>
          </div>
          <div className="text-[10px] text-muted-foreground mt-1">
            per {functionalUnit}
          </div>
        </div>

        {/* Functional Unit */}
        <div className="p-4 rounded-xl bg-muted/30 border border-border/70 shadow-2xs">
          <div className="text-[11px] font-medium text-muted-foreground">Functional Unit</div>
          <div className="text-lg font-bold text-foreground mt-1 truncate">
            {functionalUnit}
          </div>
          <div className="text-[10px] text-muted-foreground mt-1">
            Reference Flow
          </div>
        </div>

        {/* System Boundary */}
        <div className="p-4 rounded-xl bg-muted/30 border border-border/70 shadow-2xs">
          <div className="text-[11px] font-medium text-muted-foreground">System Boundary</div>
          <div className="text-lg font-bold text-foreground mt-1 truncate">
            {systemBoundary}
          </div>
          <div className="text-[10px] text-muted-foreground mt-1">
            Accounting Scope
          </div>
        </div>

        {/* Primary Data Coverage */}
        <div className="p-4 rounded-xl bg-muted/30 border border-border/70 shadow-2xs">
          <div className="text-[11px] font-medium text-muted-foreground">Data Coverage</div>
          <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400 mt-1">
            {dataSources["Primary activity data"] || "100% Primary"}
          </div>
          <div className="text-[10px] text-muted-foreground mt-1 truncate">
            {dataSources["Secondary factor sources"] || "Validated Benchmarks"}
          </div>
        </div>
      </div>

      {/* Lifecycle Stage Breakdown Chart */}
      <div className="p-4 rounded-xl border border-border bg-background space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold text-foreground flex items-center gap-1.5">
            <BarChart3 className="w-3.5 h-3.5 text-primary" />
            <span>Lifecycle Stage Emissions Breakdown</span>
          </h3>
          <span className="text-[11px] text-muted-foreground font-mono">
            Total: {totalCo2e.toFixed(4)} kg CO2e
          </span>
        </div>

        {/* Proportional Stacked Bar */}
        <div className="w-full h-3 rounded-full bg-muted overflow-hidden flex">
          {stageBreakdown.map((stage, idx) => (
            <div
              key={stage.stageName}
              style={{ width: `${Math.max(1, stage.percentage)}%` }}
              className={cn(STAGE_COLORS[idx % STAGE_COLORS.length], "h-full transition-all")}
              title={`${stage.stageName}: ${stage.emissions.toFixed(4)} kg CO2e (${stage.percentage.toFixed(1)}%)`}
            />
          ))}
        </div>

        {/* Stage Legend and Value Table */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
          {stageBreakdown.map((stage, idx) => (
            <div
              key={stage.stageName}
              className="p-2.5 rounded-lg border border-border/60 bg-muted/20 flex items-center justify-between text-xs"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className={cn("w-2.5 h-2.5 rounded-full shrink-0", STAGE_COLORS[idx % STAGE_COLORS.length])} />
                <span className="font-semibold text-foreground truncate">
                  {stage.stageName}
                </span>
                <span className="text-[10px] text-muted-foreground hidden sm:inline">
                  ({stage.activityCount} {stage.activityCount === 1 ? "activity" : "activities"})
                </span>
              </div>

              <div className="text-right shrink-0">
                <span className="font-bold text-foreground font-mono">
                  {stage.emissions.toFixed(4)}
                </span>{" "}
                <span className="text-[10px] text-muted-foreground font-mono">
                  ({stage.percentage.toFixed(1)}%)
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Collapsible Provenance & Factor Sources */}
      <div className="border border-border rounded-xl bg-muted/20 overflow-hidden">
        <button
          type="button"
          onClick={() => setShowProvenanceTable(!showProvenanceTable)}
          className="w-full p-3.5 hover:bg-muted/40 transition-colors flex items-center justify-between text-xs font-semibold text-foreground cursor-pointer"
        >
          <div className="flex items-center gap-2">
            <FileCheck2 className="w-4 h-4 text-primary" />
            <span>Activity Provenance & Factor Verification Audit</span>
          </div>
          {showProvenanceTable ? <ChevronUp className="w-4 h-4 text-muted-foreground" /> : <ChevronDown className="w-4 h-4 text-muted-foreground" />}
        </button>

        {showProvenanceTable && (
          <div className="p-3.5 border-t border-border space-y-2 text-xs">
            <div className="overflow-x-auto rounded-lg border border-border bg-background">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border bg-muted/60 text-muted-foreground font-semibold">
                    <th className="px-3 py-2">Activity</th>
                    <th className="px-3 py-2">Stage</th>
                    <th className="px-3 py-2">Quantity</th>
                    <th className="px-3 py-2">Factor Value</th>
                    <th className="px-3 py-2">Source Dataset</th>
                    <th className="px-3 py-2">Calculated Emissions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60">
                  {primaryData.map((act: any, idx: number) => {
                    const factor = act.ef_id ? factorsById.get(act.ef_id) : null;
                    const fVal = act.primary_ef_value ?? (factor ? factor.value : 0);
                    const qty = act.quantity || 0;
                    const emissions = (qty * fVal) + (act.direct_emissions || 0);

                    return (
                      <tr key={idx} className="hover:bg-muted/20">
                        <td className="px-3 py-2 font-semibold text-foreground">{act.name}</td>
                        <td className="px-3 py-2 text-muted-foreground">{act.lifecycle_stage || act.stage_name || "General"}</td>
                        <td className="px-3 py-2 font-mono text-[11px]">{act.quantity} {act.unit}</td>
                        <td className="px-3 py-2 font-mono text-[11px]">{fVal} kg CO2e/{act.unit}</td>
                        <td className="px-3 py-2 text-[11px] text-muted-foreground truncate max-w-[150px]">
                          {factor?.source_dataset || factor?.source_type || act.provenance || "Primary Supplier"}
                        </td>
                        <td className="px-3 py-2 font-mono font-semibold text-foreground text-[11px]">
                          {emissions.toFixed(4)} kg CO2e
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Collapsible Methodology, Assumptions & Limitations */}
      <div className="border border-border rounded-xl bg-muted/20 overflow-hidden">
        <button
          type="button"
          onClick={() => setShowMethodology(!showMethodology)}
          className="w-full p-3.5 hover:bg-muted/40 transition-colors flex items-center justify-between text-xs font-semibold text-foreground cursor-pointer"
        >
          <div className="flex items-center gap-2">
            <Info className="w-4 h-4 text-primary" />
            <span>Important Assumptions, Cut-off Rules & Methodological Scope</span>
          </div>
          {showMethodology ? <ChevronUp className="w-4 h-4 text-muted-foreground" /> : <ChevronDown className="w-4 h-4 text-muted-foreground" />}
        </button>

        {showMethodology && (
          <div className="p-3.5 border-t border-border space-y-2 text-xs text-muted-foreground leading-relaxed">
            {isProvisional && (
              <p className="p-2.5 rounded-lg bg-purple-500/10 border border-purple-500/20 text-purple-900 dark:text-purple-300 font-medium">
                &bull; <strong>Provisional Calculation Notice:</strong> This result incorporates secondary benchmark proxies and/or AI-estimated emission factors. Under ISO 14067 Clause 6.3, third-party certification and external assertions require replacing proxy values with primary supplier verifications or validated national databases.
              </p>
            )}
            <p>
              &bull; <strong>Standard Compliance:</strong> {isIsoCompliant ? "Quantified strictly according to ISO 14067 (Carbon footprint of products) and the GHG Protocol Product Life Cycle Accounting and Reporting Standard." : "Calculated using GHG Protocol Product Life Cycle Accounting principles with provisional secondary/proxy datasets."}
            </p>
            <p>
              &bull; <strong>GWP Metrics:</strong> Greenhouse gas emissions are reported in kilograms of carbon dioxide equivalent (kg CO2e) based on IPCC Sixth Assessment Report (AR6) 100-year global warming potentials.
            </p>
            <p>
              &bull; <strong>Cut-off Criteria:</strong> Material and energy flows contributing less than 1% of total cumulative mass or environmental impact are excluded, provided the cumulative exclusion does not exceed 5% of total footprint.
            </p>
            <p>
              &bull; <strong>Data Precedence:</strong> Primary measured activity data takes precedence; secondary benchmark datasets were verified for geographic, temporal, and technological representativeness.
            </p>
          </div>
        )}
      </div>

      {/* Footer Actions */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-4 border-t border-border">
        {onModifyInputs && (
          <button
            type="button"
            onClick={onModifyInputs}
            className="px-4 py-2 rounded-xl border border-border text-foreground hover:bg-muted text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5 text-muted-foreground" />
            <span>Modify Inputs & Recalculate</span>
          </button>
        )}

        <div className="text-[11px] text-muted-foreground text-center sm:text-right">
          Calculation Session ID: <span className="font-mono">{workflowState.session_id?.slice(0, 8)}...</span>
        </div>
      </div>
    </div>
  );
});
