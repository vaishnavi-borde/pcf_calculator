import { useState, useEffect, useCallback } from "react";
import { apiClient } from "@/lib/api";
import { CalculationState, APIError } from "@/types/api";
import { AxiosError } from "axios";

export function useCalculation(id: string) {
  const [state, setState] = useState<CalculationState | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const formatError = (err: unknown): string => {
    const axiosError = err as AxiosError<APIError>;
    const detail = axiosError.response?.data?.detail;
    if (Array.isArray(detail)) {
      return detail.map((d: any) => `${d.loc?.join(".")}: ${d.msg}`).join(", ");
    }
    if (typeof detail === "string") {
      return detail;
    }
    return axiosError.message || "An unknown error occurred";
  };

  const fetchState = useCallback(async () => {
    try {
      setError(null);
      const res = await apiClient.get<CalculationState>(`/calculations/${id}/result`);
      const data = res.data as any;
      if (data.workflow_status && !data.status) {
        data.status = data.workflow_status;
      }
      setState(data);
    } catch (err) {
      setError(formatError(err) || "Failed to load calculation");
    } finally {
      setIsLoading(false);
    }
  }, [id]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchState();
  }, [fetchState]);

  const sendMessage = async (message: string) => {
    if (!message.trim() || isSubmitting) return;
    
    setIsSubmitting(true);
    setError(null);
    try {
      const res = await apiClient.post<CalculationState>(`/calculations/${id}/message`, {
        message: message
      });
      const data = res.data as any;
      if (data.workflow_status && !data.status) {
        data.status = data.workflow_status;
      }
      setState(data);
    } catch (err) {
      setError(formatError(err) || "Failed to send message");
      throw err; // Allow caller to handle if needed
    } finally {
      setIsSubmitting(false);
    }
  };

  const submitAction = async (payload: Record<string, unknown>) => {
    if (isSubmitting) return;
    
    setIsSubmitting(true);
    setError(null);
    try {
      let endpoint = `/calculations/${id}/message`;
      if (state?.status === "WAITING_FOR_SCOPE") {
        endpoint = `/calculations/${id}/scope`;
      } else if (state?.status === "WAITING_FOR_LIFECYCLE_CONFIRMATION") {
        endpoint = `/calculations/${id}/lifecycle/confirm`;
      } else if (state?.status === "WAITING_FOR_DATA") {
        endpoint = `/calculations/${id}/data`;
      } else if (state?.status === "WAITING_FOR_SECONDARY_ACCEPTANCE") {
        endpoint = `/calculations/${id}/secondary/accept`;
      } else if (state?.status === "WAITING_FOR_PROXY_ACCEPTANCE") {
        endpoint = `/calculations/${id}/proxy/accept`;
      }
      
      const res = await apiClient.post<CalculationState>(endpoint, payload);
      const data = res.data as any;
      if (data.workflow_status && !data.status) {
        data.status = data.workflow_status;
      }
      setState(data);
    } catch (err) {
      setError(formatError(err) || "Failed to submit action");
      throw err;
    } finally {
      setIsSubmitting(false);
    }
  };

  const retryCalculation = async () => {
    if (isSubmitting) return;
    
    setIsSubmitting(true);
    setError(null);
    try {
      const res = await apiClient.post<CalculationState>(`/calculations/${id}/retry`);
      const data = res.data as any;
      if (data.workflow_status && !data.status) {
        data.status = data.workflow_status;
      }
      setState(data);
    } catch (err) {
      setError(formatError(err) || "Failed to retry calculation");
      throw err;
    } finally {
      setIsSubmitting(false);
    }
  };

  return {
    state,
    isLoading,
    error,
    isSubmitting,
    sendMessage,
    submitAction,
    retryCalculation,
    refresh: fetchState
  };
}
