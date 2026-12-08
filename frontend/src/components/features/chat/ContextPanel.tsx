"use client";

import React, { useState } from "react";
import { Info, Layers, Beaker, CheckCircle2, X } from "lucide-react";
import { cn } from "@/lib/utils";

interface ContextPanelProps {
  workflowState?: any;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export const ContextPanel = React.memo(({
  workflowState,
  mobileOpen = false,
  onCloseMobile,
}: ContextPanelProps) => {
  const [activeTab, setActiveTab] = useState<"product" | "lifecycle" | "data">("product");

  return (
    <>
      {/* Mobile / Tablet Drawer Backdrop (< xl) */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/45 backdrop-blur-xs xl:hidden"
          onClick={onCloseMobile}
        />
      )}

      <div
        className={cn(
          "flex-col border-l border-border bg-card xl:bg-card/50 xl:backdrop-blur-sm h-full overflow-hidden transition-transform duration-300 ease-in-out",
          "fixed inset-y-0 right-0 z-50 w-96 max-w-[90vw] shadow-2xl xl:shadow-none xl:static xl:z-10 xl:flex xl:translate-x-0",
          mobileOpen ? "flex translate-x-0" : "hidden xl:flex translate-x-full"
        )}
      >
        {/* Header */}
        <div className="p-4 border-b border-border bg-card shrink-0 flex items-center justify-between">
          <h2 className="font-semibold text-foreground flex items-center gap-2">
            <Info className="w-4 h-4 text-primary" />
            Context Details
          </h2>
          {onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close context details"
              className="xl:hidden p-1.5 rounded-lg text-muted-foreground hover:text-foreground hover:bg-muted transition-colors cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

      {/* Tabs */}
      <div className="flex items-center px-4 pt-2 border-b border-border bg-card shrink-0">
        <button
          onClick={() => setActiveTab("product")}
          className={cn(
            "px-4 py-2 text-sm font-medium border-b-2 transition-colors",
            activeTab === "product" ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"
          )}
        >
          Product
        </button>
        <button
          onClick={() => setActiveTab("lifecycle")}
          className={cn(
            "px-4 py-2 text-sm font-medium border-b-2 transition-colors",
            activeTab === "lifecycle" ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"
          )}
        >
          Lifecycle
        </button>
        <button
          onClick={() => setActiveTab("data")}
          className={cn(
            "px-4 py-2 text-sm font-medium border-b-2 transition-colors",
            activeTab === "data" ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-foreground"
          )}
        >
          Data
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        {activeTab === "product" && (
          <div className="space-y-4 animate-in fade-in slide-in-from-right-4 duration-300">
            <div className="p-4 rounded-xl bg-card border border-border shadow-sm">
              <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
                <Beaker className="w-4 h-4 text-secondary" />
                System Boundaries
              </h3>
              <div className="space-y-2">
                <div className="flex justify-between items-center text-sm">
                  <span className="text-muted-foreground">Product</span>
                  <span className="font-medium text-right max-w-[150px] truncate">{workflowState?.product_name || "Unknown"}</span>
                </div>
                {workflowState?.product_classification && (
                  <>
                    <div className="flex justify-between items-center text-sm">
                      <span className="text-muted-foreground">Category</span>
                      <span className="font-medium text-right max-w-[150px] truncate">{workflowState.product_classification.category}</span>
                    </div>
                    <div className="flex justify-between items-start text-sm mt-1">
                      <span className="text-muted-foreground">Materials</span>
                      <span className="font-medium text-right max-w-[150px] text-xs leading-tight">
                        {workflowState.product_classification.material_profile?.join(", ")}
                      </span>
                    </div>
                  </  >
                )}
                <div className="flex justify-between items-center text-sm pt-1 mt-1 border-t border-border/50">
                  <span className="text-muted-foreground">Boundary</span>
                  <span className="font-medium text-right max-w-[150px] truncate">{workflowState?.system_boundary || "Pending"}</span>
                </div>
                <div className="flex justify-between items-center text-sm">
                  <span className="text-muted-foreground">Functional Unit</span>
                  <span className="font-medium text-right max-w-[150px] truncate">{workflowState?.functional_unit || "Pending"}</span>
                </div>
                <div className="flex justify-between items-center text-sm">
                  <span className="text-muted-foreground">Status</span>
                  <span className="px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-700 dark:text-blue-300 text-xs font-medium border border-blue-500/30">
                    {workflowState?.status || "Drafting"}
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === "lifecycle" && (
          <div className="space-y-4 animate-in fade-in slide-in-from-right-4 duration-300">
            <div className="p-4 rounded-xl bg-card border border-border shadow-sm">
              <h3 className="text-sm font-semibold text-foreground mb-4 flex items-center gap-2">
                <Layers className="w-4 h-4 text-secondary" />
                Detected Stages
              </h3>
              <div className="relative border-l-2 border-muted ml-3 space-y-6 pb-2">
                {workflowState?.lifecycle_plan?.stages ? (
                  workflowState.lifecycle_plan.stages
                  .filter((stage: any) => stage.applicable !== false)
                  .map((stage: any, i: number) => (
                    <div key={i} className="relative pl-5">
                      <div className="absolute w-3 h-3 bg-primary rounded-full -left-[7px] top-1 border-2 border-background" />
                      <div className="text-sm font-medium text-foreground">{stage.name}</div>
                      {stage.required_activity_data && stage.required_activity_data.length > 0 ? (
                        <div className="mt-1.5 space-y-1">
                           {stage.required_activity_data.map((req: any, idx: number) => (
                              <div key={idx} className="text-xs text-muted-foreground flex items-center gap-1.5">
                                 <div className="w-1 h-1 rounded-full bg-border" />
                                 <span>{req.label} &mdash; {req.unit}</span>
                              </div>
                           ))}
                        </div>
                      ) : (
                        stage.description && <div className="text-xs text-muted-foreground mt-1">{stage.description}</div>
                      )}
                    </div>
                  ))
                ) : workflowState?.lifecycle_stages?.map((stage: string, i: number) => (
                  <div key={i} className="relative pl-5">
                    <div className="absolute w-3 h-3 bg-primary rounded-full -left-[7px] top-1 border-2 border-background" />
                    <div className="text-sm font-medium text-foreground">{stage}</div>
                  </div>
                )) || (
                  <div className="relative pl-5">
                    <div className="absolute w-3 h-3 bg-muted rounded-full -left-[7px] top-1 border-2 border-background" />
                    <div className="text-sm font-medium text-muted-foreground">No stages defined yet</div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {activeTab === "data" && (
          <div className="space-y-4 animate-in fade-in slide-in-from-right-4 duration-300">
            {workflowState?.status === "DONE" && workflowState?.total_co2e !== undefined ? (
              <div className="flex flex-col items-center justify-center p-8 text-center bg-emerald-500/10 border border-emerald-500/30 rounded-xl">
                <CheckCircle2 className="w-8 h-8 text-emerald-600 dark:text-emerald-400 mb-2" />
                <h3 className="text-sm font-medium text-emerald-800 dark:text-emerald-200">Calculation Complete</h3>
                <p className="text-lg font-bold text-emerald-700 dark:text-emerald-300 mt-2">{workflowState.total_co2e.toFixed(2)} kg CO2e</p>
              </div>
            ) : workflowState?.activity_summary?.length > 0 ? (
               <div className="flex flex-col p-4 bg-card border border-border rounded-xl space-y-3">
                 <div className="flex items-center justify-between border-b border-border/60 pb-2">
                   <h3 className="text-sm font-semibold">Activity & Factor Status</h3>
                   <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-muted text-muted-foreground">
                     {workflowState.data_source_mode || "combination"}
                   </span>
                 </div>
                 <div className="space-y-2">
                   {workflowState.activity_summary.map((item: any, i: number) => (
                      <div key={i} className="text-xs p-2 rounded-lg bg-muted/40 border border-border/40 space-y-1">
                         <div className="flex justify-between items-start">
                           <span className="font-medium text-foreground">{item.activity_name}</span>
                           <span className={cn(
                             "text-[9px] font-bold px-1.5 py-0.5 rounded",
                             item.status === "MATCHED" || item.status === "RESOLVED"
                               ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                               : item.status === "REVIEW_REQUIRED"
                               ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                               : "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300"
                           )}>
                             {item.status}
                           </span>
                         </div>
                         <div className="flex justify-between text-muted-foreground text-[11px]">
                           <span>Qty: {item.quantity !== null && item.quantity !== undefined ? `${item.quantity} ${item.unit}` : "Missing"}</span>
                           <span className={item.primary_quantity_accepted ? "text-emerald-600 font-medium" : "text-rose-500 font-medium"}>
                             {item.primary_quantity_accepted ? "Primary Accepted" : "Missing Qty"}
                           </span>
                         </div>
                         <div className="text-[10px] text-muted-foreground truncate" title={item.action_needed || item.reason}>
                           {item.action_needed || item.reason}
                         </div>
                      </div>
                   ))}
                 </div>
               </div>
            ) : workflowState?.primary_data?.length > 0 ? (
               <div className="flex flex-col p-4 bg-card border border-border rounded-xl">
                 <h3 className="text-sm font-medium mb-3">Collected Data</h3>
                 {workflowState.primary_data.map((d: any, i: number) => (
                    <div key={i} className="text-xs flex justify-between py-1 border-b border-border/50">
                       <span>{d.name}</span>
                       <span className="font-semibold">{d.quantity} {d.unit}</span>
                    </div>
                 ))}
               </div>
            ) : (
              <div className="flex flex-col items-center justify-center p-8 text-center bg-card border border-border rounded-xl border-dashed">
                <CheckCircle2 className="w-8 h-8 text-muted-foreground mb-2 opacity-50" />
                <h3 className="text-sm font-medium text-foreground">No data requirements yet</h3>
                <p className="text-xs text-muted-foreground mt-1">Data requirements will appear here once stages are defined.</p>
              </div>
            )}
          </div>
        )}
      </div>
      </div>
    </>
  );
});
