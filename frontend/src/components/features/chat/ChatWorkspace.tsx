"use client";

import React, { useState, useRef, useEffect, useCallback, memo } from "react";
import { 
  Send, 
  Bot, 
  User as UserIcon, 
  CheckCircle2, 
  ChevronDown, 
  ChevronUp, 
  Sparkles, 
  Layers, 
  Database, 
  ShieldAlert,
  ArrowRight,
  Calculator,
  RefreshCw,
  Search,
  BarChart3,
  Info
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { usePreferences } from "@/lib/preferences";
import { cn } from "@/lib/utils";
import { useRouter } from "next/navigation";

import { ContextPanel } from "./ContextPanel";
import { SelectDropdown, DropdownOption } from "./SelectDropdown";
import { WorkflowStepper, WorkflowStageId } from "./WorkflowStepper";
import { ActivityDataSection, ActivityClarification } from "./ActivityDataSection";
import { FactorResolutionSection } from "./FactorResolutionSection";
import { PcfResultsSection } from "./PcfResultsSection";
import { DataStrategy } from "./DataPrecedenceCards";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
}

// Predefined dropdown options for standard lifecycle boundaries
const BOUNDARY_OPTIONS: DropdownOption[] = [
  { value: "Cradle-to-Grave", label: "Cradle-to-Grave", description: "Full lifecycle: raw material extraction, production, distribution, use, and end-of-life disposal" },
  { value: "Cradle-to-Gate", label: "Cradle-to-Gate", description: "Raw material extraction through factory gate (excludes customer use and disposal)" },
  { value: "Gate-to-Gate", label: "Gate-to-Gate", description: "Specific manufacturing and assembly processes within the reporting organization's facilities" },
];

// Clean Markdown renderer that suppresses redundant 7-column ASCII tables in chat bubbles
const MarkdownContent = memo(function MarkdownContent({ content }: { content: string }) {
  // If the message contains the backend's repetitive ASCII resolution table, replace it with a clean concise notice
  if (content.includes("| Lifecycle Stage | Activity |") || content.includes("| :--- | :--- |")) {
    const textBefore = content.split("### Activity Data & Emission Factor Resolution Summary")[0] || "";
    const cleanBefore = textBefore.trim();

    return (
      <div className="space-y-2">
        {cleanBefore && <p className="text-sm leading-relaxed">{cleanBefore}</p>}
        <div className="p-3 rounded-xl bg-primary/10 border border-primary/20 text-xs flex items-center gap-2.5 text-foreground font-medium">
          <CheckCircle2 className="w-4 h-4 text-primary shrink-0" />
          <span>
            Activity and emission factor resolution statuses are updated. See the interactive Resolution section below for details.
          </span>
        </div>
      </div>
    );
  }

  const lines = content.split("\n");
  const elements: React.ReactNode[] = [];
  let tableRows: string[][] = [];
  let inTable = false;

  const flushTable = (key: number) => {
    if (tableRows.length > 0) {
      const header = tableRows[0];
      const dataRows = tableRows.slice(1).filter(r => !r.every(c => c.trim().match(/^:?-+:?$/)));
      elements.push(
        <div key={`table-${key}`} className="my-2.5 overflow-x-auto rounded-xl border border-border bg-card shadow-xs">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-border bg-muted/60">
                {header.map((col, idx) => (
                  <th key={idx} className="px-3 py-2 font-semibold text-foreground whitespace-nowrap">
                    {col.trim()}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border/60">
              {dataRows.map((row, rIdx) => (
                <tr key={rIdx} className={cn("hover:bg-muted/40 transition-colors", rIdx % 2 === 1 && "bg-muted/20")}>
                  {row.map((cell, cIdx) => (
                    <td key={cIdx} className="px-3 py-2 text-foreground/90 leading-tight">
                      {cell.trim()}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      tableRows = [];
      inTable = false;
    }
  };

  lines.forEach((line, idx) => {
    const trimmed = line.trim();
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      inTable = true;
      const cols = trimmed.slice(1, -1).split("|");
      tableRows.push(cols);
    } else {
      if (inTable) {
        flushTable(idx);
      }
      if (trimmed.startsWith("### ")) {
        elements.push(<h3 key={idx} className="font-semibold text-base text-foreground mt-3 mb-1">{trimmed.replace("### ", "")}</h3>);
      } else if (trimmed.startsWith("## ")) {
        elements.push(<h2 key={idx} className="font-bold text-lg text-foreground mt-4 mb-2">{trimmed.replace("## ", "")}</h2>);
      } else if (trimmed.startsWith("# ")) {
        elements.push(<h1 key={idx} className="font-bold text-xl text-foreground mt-4 mb-2">{trimmed.replace("# ", "")}</h1>);
      } else if (trimmed.startsWith("- ")) {
        elements.push(<li key={idx} className="ml-4 list-disc text-sm">{trimmed.replace("- ", "")}</li>);
      } else if (trimmed === "") {
        elements.push(<div key={idx} className="h-1.5" />);
      } else {
        elements.push(<p key={idx} className="text-sm leading-relaxed">{trimmed}</p>);
      }
    }
  });

  if (inTable) {
    flushTable(lines.length);
  }

  return <div className="space-y-1">{elements}</div>;
});

export const ChatWorkspace = ({ conversationId }: { conversationId?: string }) => {
  const router = useRouter();
  const { user } = useAuth();
  const { showContextPanel } = usePreferences();
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "intro",
      role: "assistant",
      content: "Hello! I am your PCF AI Consultant. I can help you calculate and analyze your Product Carbon Footprint deterministically. What product are we analyzing today?",
      timestamp: new Date()
    }
  ]);
  const [input, setInput] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(conversationId || null);
  const [workflowState, setWorkflowState] = useState<any>(null);

  // Active Stepper Stage: "product" | "activity" | "resolution" | "results"
  const [activeStage, setActiveStage] = useState<WorkflowStageId>("product");

  // Data Precedence Strategy: "combination" (default/recommended), "manual", or "secondary"
  const [dataStrategy, setDataStrategy] = useState<DataStrategy>("combination");
  const [clarifications, setClarifications] = useState<Record<string, ActivityClarification>>({});
  const [units, setUnits] = useState<Record<string, string>>({});

  // Activity quantities managed in React state to ensure persistence across renders, collapses, and mode changes
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const [submissionStatus, setSubmissionStatus] = useState<"idle" | "submitting" | "submitted" | "failed">("idle");
  const [submissionError, setSubmissionError] = useState<string | null>(null);
  const [isCollectionOpen, setIsCollectionOpen] = useState(true);
  const [isMobileContextOpen, setIsMobileContextOpen] = useState(false);
  const justCreatedSessionRef = useRef<string | null>(null);
  const prevMsgCountRef = useRef<number>(1);

  // Synchronize entered values and data strategy from workflowState
  useEffect(() => {
    if (workflowState?.primary_data && workflowState.primary_data.length > 0) {
      setQuantities(prev => {
        const nextQ = { ...prev };
        workflowState.primary_data.forEach((act: any) => {
          const key = act.requirement_id || act.id;
          if (act.quantity !== null && act.quantity !== undefined && nextQ[key] === undefined) {
            nextQ[key] = String(act.quantity);
          }
        });
        return nextQ;
      });
    } else if (workflowState?.activity_summary && workflowState.activity_summary.length > 0) {
      setQuantities(prev => {
        const nextQ = { ...prev };
        workflowState.activity_summary.forEach((item: any) => {
          const key = item.requirement_id;
          if (item.quantity !== null && item.quantity !== undefined && nextQ[key] === undefined) {
            nextQ[key] = String(item.quantity);
          }
        });
        return nextQ;
      });
    }

    if (workflowState?.data_source_mode) {
      const mode = workflowState.data_source_mode;
      if (mode === "manual" || mode === "combination" || mode === "secondary") {
        setDataStrategy(mode);
      }
    }

    // Automatically synchronize the active workflow stage based on backend status
    const status = workflowState?.status;
    if (status === "CALCULATED" || status === "DEMO_CALCULATED" || status === "VALIDATED_PCF" || status === "PROVISIONAL_PCF") {
      setActiveStage("results");
      setIsCollectionOpen(false);
      setSubmissionStatus("submitted");
    } else if (status === "REVIEW_REQUIRED" || status === "NEEDS_FACTOR") {
      setActiveStage("resolution");
      setIsCollectionOpen(false);
      setSubmissionStatus("submitted");
    } else if (status === "DATA_COLLECTION") {
      setActiveStage("activity");
      setIsCollectionOpen(true);
    } else if (status === "SET_BOUNDARY" || status === "CLARIFICATION_REQUIRED") {
      setActiveStage("product");
    }
  }, [workflowState]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    if (messages.length > prevMsgCountRef.current) {
      scrollToBottom();
    }
    prevMsgCountRef.current = messages.length;
  }, [messages.length]);

  useEffect(() => {
    if (conversationId !== sessionId) {
      setSessionId(conversationId || null);
      if (conversationId) {
        if (justCreatedSessionRef.current !== conversationId) {
          setMessages([{
            id: "intro",
            role: "assistant",
            content: "Loading conversation...",
            timestamp: new Date()
          }]);
        }
      } else {
        setMessages([{
          id: "intro",
          role: "assistant",
          content: "Hello! I am your PCF AI Consultant. I can help you calculate and analyze your Product Carbon Footprint deterministically. What product are we analyzing today?",
          timestamp: new Date()
        }]);
        setWorkflowState(null);
      }
    }
  }, [conversationId, sessionId]);

  useEffect(() => {
    if (sessionId && user) {
      if (justCreatedSessionRef.current === sessionId) {
        justCreatedSessionRef.current = null;
        return;
      }
      import("@/lib/api").then(({ apiClient }) => {
        apiClient.get(`/v1/conversations/${sessionId}`)
          .then((res) => {
             const { messages: dbMessages, state: sessionData } = res.data;
             if (sessionData) {
                 setWorkflowState(sessionData);
             }
             if (dbMessages && dbMessages.length > 0) {
                 const mappedMessages = dbMessages.map((m: any, i: number) => ({
                     id: `hist-${i}`,
                     role: m.role,
                     content: m.content,
                     timestamp: new Date()
                 }));
                 setMessages([{
                      id: "intro",
                      role: "assistant",
                      content: "Hello! I am your PCF AI Consultant. I can help you calculate and analyze your Product Carbon Footprint deterministically. What product are we analyzing today?",
                      timestamp: new Date()
                 }, ...mappedMessages]);
             }
          })
          .catch((err) => {
              console.error("Failed to load session:", err);
              if (err.response?.status === 404) {
                  // Stale or deleted session ID: reset and navigate to home
                  setSessionId(null);
                  setWorkflowState(null);
                  router.push("/");
              } else if (err.response?.status === 501) {
                  setMessages([{
                      id: "intro",
                      role: "assistant",
                      content: "Database Configuration Error: The required conversation tables are unavailable in the current database. Please run the production database migrations to enable persistence.",
                      timestamp: new Date()
                  }]);
              }
        });
      });
    }
  }, [sessionId, user]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMessage = input.trim();
    const newMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: userMessage,
      timestamp: new Date()
    };

    setMessages((prev) => [...prev, newMessage]);
    setInput("");
    setLoading(true);

    try {
      const { apiClient } = await import("@/lib/api");
      let res;
      
      if (!sessionId) {
        res = await apiClient.post("/v1/workflow/start", { message: userMessage });
        justCreatedSessionRef.current = res.data.session_id;
        setSessionId(res.data.session_id);
        router.push(`/chat/${res.data.session_id}`);
      } else {
        try {
          res = await apiClient.post(`/v1/workflow/clarify/${sessionId}`, { message: userMessage });
        } catch (clarifyErr: any) {
          if (clarifyErr.response?.status === 404) {
            // Gracefully recover from stale session by starting a fresh workflow session
            res = await apiClient.post("/v1/workflow/start", { message: userMessage });
            justCreatedSessionRef.current = res.data.session_id;
            setSessionId(res.data.session_id);
            router.push(`/chat/${res.data.session_id}`);
          } else {
            throw clarifyErr;
          }
        }
      }

      const state = res.data;
      setWorkflowState(state);
      
      let reply = "";
      if (state.messages && state.messages.length > 0) {
          const lastMsg = state.messages[state.messages.length - 1];
          if (lastMsg.role === "assistant") {
              reply = lastMsg.content;
          }
      }
      
      if (!reply) {
          reply = "Status: " + state.status;
      }

      const responseMessage: Message = {
        id: Date.now().toString() + "-ai",
        role: "assistant",
        content: reply,
        timestamp: new Date()
      };
      setMessages((prev) => [...prev, responseMessage]);

    } catch (error: unknown) {
      console.error(error);
      const err = error as any;
      
      let msgContent = "Sorry, there was an error connecting to the backend. " + (err.response?.data?.detail || err.message);
      if (err.response?.status === 501) {
          msgContent = "Database Configuration Error: The required conversation tables are unavailable in the current database. Please run the production database migrations to enable persistence.";
      }
      
      const errorMessage: Message = {
        id: Date.now().toString() + "-err",
        role: "assistant",
        content: msgContent,
        timestamp: new Date()
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  const [boundaryForm, setBoundaryForm] = useState({
    functionalUnit: "1 unit",
    systemBoundary: "Cradle-to-Grave"
  });

  const handleBoundarySelect = async () => {
    if (loading || !sessionId) return;
    
    const newMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: `Functional Unit: ${boundaryForm.functionalUnit}\nBoundary: ${boundaryForm.systemBoundary}`,
      timestamp: new Date()
    };
    setMessages((prev) => [...prev, newMessage]);
    setLoading(true);

    try {
      const { apiClient } = await import("@/lib/api");
      const res = await apiClient.post(`/v1/workflow/set_boundary/${sessionId}`, { 
         functional_unit: boundaryForm.functionalUnit,
         system_boundary: boundaryForm.systemBoundary
      });
      
      const state = res.data;
      setWorkflowState(state);
      
      let reply = "";
      if (state.messages && state.messages.length > 0) {
          const lastMsg = state.messages[state.messages.length - 1];
          if (lastMsg.role === "assistant") {
              reply = lastMsg.content;
          }
      }
      
      if (!reply) {
          reply = "Status: " + state.status;
      }

      const responseMessage: Message = {
        id: Date.now().toString() + "-ai",
        role: "assistant",
        content: reply,
        timestamp: new Date()
      };
      setMessages((prev) => [...prev, responseMessage]);

    } catch (error: unknown) {
      console.error(error);
      const err = error as any;
      let msgContent = "Sorry, there was an error connecting to the backend. " + (err.response?.data?.detail || err.message);
      setMessages((prev) => [...prev, {
        id: Date.now().toString() + "-err",
        role: "assistant",
        content: msgContent,
        timestamp: new Date()
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleClarificationChange = useCallback((reqId: string, field: keyof ActivityClarification, value: string) => {
    setClarifications(prev => ({
      ...prev,
      [reqId]: {
        ...prev[reqId],
        [field]: value
      }
    }));
  }, []);

  const handleQuantityChange = useCallback((reqId: string, val: string) => {
    setQuantities(prev => ({ ...prev, [reqId]: val }));
  }, []);

  const handleUnitChange = useCallback((reqId: string, unit: string) => {
    setUnits(prev => ({ ...prev, [reqId]: unit }));
  }, []);

  const handleToggleCollection = useCallback(() => {
    setIsCollectionOpen(prev => !prev);
  }, []);

  const handleJumpToActivities = useCallback(() => {
    setActiveStage("activity");
    setIsCollectionOpen(true);
  }, []);

  const handleJumpToResolution = useCallback(() => {
    setActiveStage("resolution");
  }, []);

  const handleCloseMobileContext = useCallback(() => {
    setIsMobileContextOpen(false);
  }, []);

  const handleStrategyChange = (newStrategy: DataStrategy) => {
    setDataStrategy(newStrategy);
    // If activity data is already recorded, trigger re-evaluation with the new strategy
    if (workflowState?.primary_data && workflowState.primary_data.length > 0) {
      handleSubmitActivityData(undefined, newStrategy, true);
    }
  };

  const handleSubmitActivityData = async (
    overrideActivities?: any[],
    modeOverride?: DataStrategy,
    isSilentRecalculate = false
  ) => {
    if (loading || !sessionId || submissionStatus === "submitting") return;
    setLoading(true);
    setSubmissionStatus("submitting");
    setSubmissionError(null);

    const activeMode = modeOverride || dataStrategy;

    try {
      let activities: any[] = [];

      if (overrideActivities && overrideActivities.length > 0) {
        activities = overrideActivities;
      } else if (workflowState?.lifecycle_plan?.stages) {
        workflowState.lifecycle_plan.stages
          .filter((stage: any) => stage.applicable !== false)
          .forEach((stage: any) => {
            stage.required_activity_data?.forEach((req: any) => {
              const reqId = req.id;
              let valStr = quantities[reqId];
              if ((valStr === undefined || valStr === "") && workflowState?.primary_data) {
                const existing = workflowState.primary_data.find((p: any) => (p.requirement_id || p.id) === reqId);
                if (existing && existing.quantity !== null && existing.quantity !== undefined) {
                  valStr = String(existing.quantity);
                }
              }
              const val = (valStr !== undefined && valStr.trim() !== "") ? parseFloat(valStr) : null;

              const clar = clarifications[reqId] || {};
              const efVal = clar.efValue ? parseFloat(clar.efValue) : undefined;
              const directEm = clar.directEmissions ? parseFloat(clar.directEmissions) : undefined;
              const selectedUnit = units[reqId] || req.unit;

              activities.push({
                id: reqId,
                requirement_id: reqId,
                name: req.label,
                stage_id: stage.id,
                lifecycle_stage: stage.name,
                quantity: val,
                unit: selectedUnit,
                data_type: val !== null ? "PRIMARY" : "MISSING",
                material_origin: clar.origin || undefined,
                transport_mode: clar.mode || undefined,
                product_form: clar.productForm || undefined,
                ef_id: clar.efId || undefined,
                primary_ef_value: efVal,
                primary_ef_unit: clar.efUnit || `kg CO2e / ${selectedUnit}`,
                direct_emissions: directEm,
                provenance: clar.provenance || undefined
              });
            });
          });
      } else if (workflowState?.primary_data && workflowState.primary_data.length > 0) {
        activities = workflowState.primary_data.map((act: any) => {
          const reqId = act.requirement_id || act.id;
          let valStr = quantities[reqId];
          if (valStr === undefined && act.quantity !== null && act.quantity !== undefined) {
            valStr = String(act.quantity);
          }
          const val = (valStr !== undefined && valStr.trim() !== "") ? parseFloat(valStr) : act.quantity;
          const clar = clarifications[reqId] || {};
          const efVal = clar.efValue ? parseFloat(clar.efValue) : act.primary_ef_value;
          const directEm = clar.directEmissions ? parseFloat(clar.directEmissions) : act.direct_emissions;
          const selectedUnit = units[reqId] || act.unit;

          return {
            ...act,
            quantity: val,
            unit: selectedUnit,
            material_origin: clar.origin || act.material_origin,
            transport_mode: clar.mode || act.transport_mode,
            product_form: clar.productForm || act.product_form,
            ef_id: clar.efId || act.ef_id,
            primary_ef_value: efVal,
            primary_ef_unit: clar.efUnit || act.primary_ef_unit || `kg CO2e / ${selectedUnit}`,
            direct_emissions: directEm,
            provenance: clar.provenance || act.provenance
          };
        });
      }

      const { apiClient } = await import("@/lib/api");
      const res = await apiClient.post(`/v1/workflow/continue/${sessionId}`, {
        activities,
        data_source_mode: activeMode,
        use_secondary_fallback: activeMode !== "manual"
      });

      const state = res.data;
      setWorkflowState(state);
      setSubmissionStatus("submitted");
      setSubmissionError(null);

      // Auto-collapse collection panel if moving to review or calculation
      if (["REVIEW_REQUIRED", "NEEDS_FACTOR", "CALCULATED", "DEMO_CALCULATED", "VALIDATED_PCF", "PROVISIONAL_PCF"].includes(state.status)) {
        setIsCollectionOpen(false);
      }

      // Generate concise human-friendly message instead of repeating 7-column ASCII table in chat
      let shortReply = "";
      if (state.status === "CALCULATED" || state.status === "VALIDATED_PCF") {
        shortReply = `Validated PCF calculation complete! Total footprint: ${state.total_co2e?.toFixed(4)} kg CO2e. View the lifecycle breakdown below.`;
      } else if (state.status === "PROVISIONAL_PCF") {
        shortReply = `Provisional PCF calculation complete: ${state.total_co2e?.toFixed(4)} kg CO2e (using proxy benchmarks or AI estimates). View the breakdown below.`;
      } else if (state.status === "DEMO_CALCULATED") {
        shortReply = `Demo calculation complete: ${state.total_co2e?.toFixed(4)} kg CO2e (using temporary test factors).`;
      } else if (state.status === "REVIEW_REQUIRED") {
        const revCount = (state.activity_summary || []).filter((s: any) => s.status === "REVIEW_REQUIRED").length;
        shortReply = `Activity data accepted. ${revCount} emission factor${revCount > 1 ? "s require" : " requires"} variant confirmation. Please select the appropriate candidate below.`;
      } else if (state.status === "NEEDS_FACTOR") {
        const needsCount = (state.activity_summary || []).filter((s: any) => s.status === "NEEDS_FACTOR").length;
        shortReply = `Activity data accepted. ${needsCount} factor${needsCount > 1 ? "s are" : " is"} unavailable in staged benchmark datasets. Enter supplier factors or retry matching below.`;
      } else if (state.status === "ERROR") {
        const errList = state.errors && state.errors.length > 0 ? state.errors.join("; ") : "Calculation error occurred.";
        shortReply = `Calculation could not complete: ${errList}`;
      } else if (state.status === "DATA_COLLECTION") {
        shortReply = "Activity data updated. Please provide quantities for all mandatory requirements.";
      } else {
        shortReply = `Status updated: ${state.status}`;
      }

      // If this is a silent recalculation/re-evaluation, do not append redundant user/assistant bubbles
      // unless calculation just finished or error occurred
      const isCalculatedOutcome = ["CALCULATED", "DEMO_CALCULATED", "VALIDATED_PCF", "PROVISIONAL_PCF"].includes(state.status);
      if (!isSilentRecalculate) {
        setMessages((prev) => [
          ...prev,
          { id: Date.now().toString(), role: "user", content: `Submitted Activity Data (Mode: ${activeMode})`, timestamp: new Date() },
          { id: Date.now().toString() + "-ai", role: "assistant", content: shortReply, timestamp: new Date() }
        ]);
      } else if (isCalculatedOutcome) {
        setActiveStage("results");
        setMessages((prev) => {
          const lastMsg = prev[prev.length - 1];
          if (lastMsg && lastMsg.role === "assistant" && (lastMsg.content.includes("calculation complete") || lastMsg.content.includes("Total footprint:"))) {
            return prev;
          }
          return [
            ...prev,
            { id: Date.now().toString() + "-ai", role: "assistant", content: shortReply, timestamp: new Date() }
          ];
        });
      } else if (state.status === "ERROR") {
        setMessages((prev) => [
          ...prev,
          { id: Date.now().toString() + "-err", role: "assistant", content: shortReply, timestamp: new Date() }
        ]);
      }
    } catch (err: any) {
      console.error("Failed to submit activity data:", err);
      const detail = err.response?.data?.detail || err.message || "Failed to connect to backend.";
      setSubmissionStatus("failed");
      setSubmissionError(detail);
      setIsCollectionOpen(true); // Keep open on failure so inputs are never lost
      if (!isSilentRecalculate) {
        setMessages((prev) => [
          ...prev,
          { id: Date.now().toString(), role: "user", content: `Submitted Activity Data (Mode: ${activeMode})`, timestamp: new Date() },
          { id: Date.now().toString() + "-err", role: "assistant", content: `Error submitting activity data: ${detail}`, timestamp: new Date() }
        ]);
      }
    } finally {
      setLoading(false);
    }
  };

  // Determine sticky footer button behavior
  const renderStickyFooter = () => {
    const status = workflowState?.status;

    if (status === "SET_BOUNDARY") {
      return (
        <div className="max-w-4xl mx-auto flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
          <div className="text-xs text-muted-foreground hidden sm:block">
            Step 1: Confirm reference flow and accounting boundary to generate required lifecycle activities.
          </div>
          <button
            type="button"
            onClick={handleBoundarySelect}
            disabled={loading || !boundaryForm.functionalUnit}
            className="w-full sm:w-auto px-6 py-2.5 bg-primary text-primary-foreground rounded-xl hover:bg-primary/90 disabled:opacity-50 transition-all flex items-center justify-center text-xs font-semibold cursor-pointer shadow-sm ml-auto"
          >
            {loading ? "Processing..." : "Confirm Boundary Configuration"}
            <ArrowRight className="w-3.5 h-3.5 ml-1.5" />
          </button>
        </div>
      );
    }

    if (status === "DATA_COLLECTION" || (activeStage === "activity" && isCollectionOpen)) {
      return (
        <div className="max-w-4xl mx-auto flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground font-medium">Mode:</span>
            <span className="px-2.5 py-1 rounded-full bg-primary/10 text-primary text-xs font-semibold uppercase tracking-wider">
              {dataStrategy}
            </span>
            <span className="text-[11px] text-muted-foreground hidden md:inline">
              {dataStrategy === "manual" ? "Primary data only" : "Primary quantities with staged benchmark fallback"}
            </span>
          </div>
          <button
            type="button"
            onClick={() => handleSubmitActivityData()}
            disabled={loading}
            className="w-full sm:w-auto px-6 py-2.5 bg-primary text-primary-foreground rounded-xl hover:bg-primary/90 disabled:opacity-50 transition-all flex items-center justify-center text-xs font-semibold cursor-pointer shadow-sm hover:shadow"
          >
            {loading ? (
              <span className="flex items-center gap-2">
                <span className="w-3.5 h-3.5 rounded-full border-2 border-white/30 border-t-white animate-spin" />
                Processing...
              </span>
            ) : (
              <span className="flex items-center gap-1.5">
                <Calculator className="w-3.5 h-3.5" />
                Submit Activity Data & Match Factors
              </span>
            )}
          </button>
        </div>
      );
    }

    if (status === "REVIEW_REQUIRED" || status === "NEEDS_FACTOR") {
      const summary = workflowState?.activity_summary || [];
      const pendingCount = summary.filter((s: any) => s.status === "REVIEW_REQUIRED" || s.status === "NEEDS_FACTOR").length;

      return (
        <div className="max-w-4xl mx-auto flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>Outstanding Factors:</span>
            <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300 font-semibold">
              {pendingCount} item{pendingCount > 1 ? "s" : ""}
            </span>
            <span className="text-[11px] hidden md:inline">
              &bull; Select candidate factors or provide supplier data to enable calculation.
            </span>
          </div>
          <button
            type="button"
            onClick={() => handleSubmitActivityData(undefined, undefined, true)}
            disabled={loading}
            className="w-full sm:w-auto px-6 py-2.5 bg-primary text-primary-foreground rounded-xl hover:bg-primary/90 disabled:opacity-50 transition-all flex items-center justify-center text-xs font-semibold cursor-pointer shadow-sm hover:shadow"
          >
            {loading ? (
              <span className="flex items-center gap-1.5">
                <span className="w-3.5 h-3.5 rounded-full border-2 border-white/30 border-t-white animate-spin" />
                Re-evaluating Factors...
              </span>
            ) : (
              <span className="flex items-center gap-1.5">
                <RefreshCw className="w-3.5 h-3.5" />
                Update Factors & Recalculate PCF
              </span>
            )}
          </button>
        </div>
      );
    }

    // Default chat composer
    return (
      <div className="max-w-4xl mx-auto">
        <form 
          onSubmit={handleSend}
          className="relative flex items-center bg-card border border-border rounded-2xl shadow-xs focus-within:ring-2 focus-within:ring-primary/20 focus-within:border-primary transition-all p-1"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Describe your product or enter additional details..."
            className="flex-1 min-w-0 bg-transparent border-none focus:outline-none px-3 sm:px-4 py-2.5 sm:py-3 text-base sm:text-sm text-foreground placeholder:text-muted-foreground"
            disabled={loading}
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="p-3 mr-1 bg-primary text-primary-foreground rounded-xl hover:bg-primary/90 disabled:opacity-50 transition-colors flex items-center justify-center cursor-pointer"
          >
            {loading ? (
              <span className="w-4 h-4 rounded-full border-2 border-white/20 border-t-white animate-spin" />
            ) : (
              <Send className="w-4 h-4" />
            )}
          </button>
        </form>
        <div className="text-center mt-2">
          <span className="text-[11px] text-muted-foreground">
            PCF results are calculated deterministically using verified greenhouse gas emission factors.
          </span>
        </div>
      </div>
    );
  };

  return (
    <div className="flex-1 flex h-full w-full min-h-0 overflow-hidden">
      <div className="flex-1 flex flex-col h-full min-h-0 bg-background relative w-full">
        {/* Sticky 4-Stage Stepper Header */}
        <WorkflowStepper
          currentStage={activeStage}
          onSelectStage={(stage) => setActiveStage(stage)}
          workflowState={workflowState}
          onOpenMobileContext={showContextPanel ? () => setIsMobileContextOpen(true) : undefined}
        />

        {/* Scrollable Main Workspace Area */}
        <div className="flex-1 overflow-y-auto overflow-x-hidden min-h-0 px-3 sm:px-4 py-4 sm:py-6 space-y-5 sm:space-y-6 pb-24 sm:pb-28">
          {/* Chat Messages Stream */}
          <div className="max-w-4xl mx-auto space-y-3.5 sm:space-y-4">
            {messages.map((msg) => (
              <div 
                key={msg.id} 
                className={cn(
                  "flex gap-2.5 sm:gap-3.5 max-w-[95%] sm:max-w-[90%]",
                  msg.role === "user" ? "ml-auto flex-row-reverse" : "mr-auto"
                )}
              >
                <div className={cn(
                  "w-7 h-7 sm:w-8 sm:h-8 rounded-xl flex items-center justify-center shrink-0 mt-0.5",
                  msg.role === "assistant" 
                    ? "bg-primary text-primary-foreground shadow-2xs" 
                    : "bg-muted text-muted-foreground"
                )}>
                  {msg.role === "assistant" ? <Bot className="w-3.5 h-3.5 sm:w-4 sm:h-4" /> : <UserIcon className="w-3.5 h-3.5 sm:w-4 sm:h-4" />}
                </div>

                <div className={cn(
                  "px-3.5 py-2.5 sm:px-4 sm:py-3 rounded-2xl text-xs sm:text-sm leading-relaxed min-w-0 break-words overflow-hidden",
                  msg.role === "user" 
                    ? "bg-primary text-primary-foreground rounded-tr-xs" 
                    : "bg-card border border-border text-foreground rounded-tl-xs shadow-xs"
                )}>
                  {msg.role === "assistant" ? (
                    <MarkdownContent content={msg.content} />
                  ) : (
                    <div className="whitespace-pre-wrap">{msg.content}</div>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* Stage 1: SET_BOUNDARY Card */}
          {workflowState?.status === "SET_BOUNDARY" && (
            <div className="bg-card border border-border rounded-2xl shadow-xs p-5 max-w-4xl mx-auto space-y-5 animate-in fade-in duration-200">
              <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
                <Layers className="w-4 h-4 text-primary" />
                <span>1. Establish Functional Unit & System Boundaries</span>
              </div>
              <p className="text-xs text-muted-foreground">
                Product identified as <span className="font-semibold text-foreground">{workflowState?.product_name || "Active Product"}</span>. Define the reference flow and lifecycle accounting boundary:
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-medium text-foreground mb-1.5 block">Functional Unit</label>
                  <input 
                    type="text"
                    value={boundaryForm.functionalUnit}
                    onChange={(e) => setBoundaryForm(prev => ({ ...prev, functionalUnit: e.target.value }))}
                    placeholder="e.g. 1 unit, 1 kg, 1 piece"
                    className="w-full bg-background border border-border focus:border-primary rounded-lg px-3 py-2 text-base sm:text-xs text-foreground focus:outline-none"
                  />
                  <span className="text-[10px] text-muted-foreground mt-1 block">
                    The reference quantity to which emissions are allocated (e.g. 1 piece, 1 kg).
                  </span>
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground mb-1.5 block">System Boundary</label>
                  <SelectDropdown
                    value={boundaryForm.systemBoundary}
                    onChange={(val) => setBoundaryForm(prev => ({ ...prev, systemBoundary: val }))}
                    options={BOUNDARY_OPTIONS}
                  />
                  <span className="text-[10px] text-muted-foreground mt-1 block">
                    Defines which lifecycle phases are included in carbon accounting.
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Stage 2: Activity Data Collection Section */}
          {workflowState?.lifecycle_plan?.stages && (
            <ActivityDataSection
              workflowState={workflowState}
              quantities={quantities}
              onQuantityChange={handleQuantityChange}
              units={units}
              onUnitChange={handleUnitChange}
              clarifications={clarifications}
              onClarificationChange={handleClarificationChange}
              dataStrategy={dataStrategy}
              onDataStrategyChange={handleStrategyChange}
              onSubmit={() => handleSubmitActivityData()}
              loading={loading}
              submissionError={submissionError}
              isOpen={isCollectionOpen}
              onToggleOpen={handleToggleCollection}
            />
          )}

          {/* Stage 3: Authoritative Factor Resolution Section */}
          {(workflowState?.status === "REVIEW_REQUIRED" || workflowState?.status === "NEEDS_FACTOR" || (workflowState?.activity_summary && workflowState.activity_summary.length > 0 && activeStage === "resolution")) && (
            <FactorResolutionSection
              workflowState={workflowState}
              clarifications={clarifications}
              onClarificationChange={handleClarificationChange}
              dataStrategy={dataStrategy}
              onDataStrategyChange={handleStrategyChange}
              onRecalculate={() => handleSubmitActivityData(undefined, undefined, true)}
              onJumpToActivities={handleJumpToActivities}
              loading={loading}
            />
          )}

          {/* Stage 4: PCF Results Section */}
          {(activeStage === "results" || ["CALCULATED", "DEMO_CALCULATED", "VALIDATED_PCF", "PROVISIONAL_PCF"].includes(workflowState?.status)) && (
            <PcfResultsSection
              workflowState={workflowState}
              onModifyInputs={handleJumpToActivities}
              onJumpToResolution={handleJumpToResolution}
              onJumpToActivities={handleJumpToActivities}
            />
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Pinned Bottom Action / Composer Bar - Always visible, never clipped */}
        <div className="shrink-0 p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:p-4 bg-background/95 backdrop-blur-md border-t border-border z-30 shadow-lg">
          {renderStickyFooter()}
        </div>
      </div>
      
      {/* Context Details Panel (Docked on XL, Slide-Over Drawer on Mobile/Tablet) */}
      {showContextPanel && (
        <ContextPanel
          workflowState={workflowState}
          mobileOpen={isMobileContextOpen}
          onCloseMobile={handleCloseMobileContext}
        />
      )}
    </div>
  );
};
