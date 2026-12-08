import axios, { AxiosInstance, AxiosError, InternalAxiosRequestConfig } from 'axios';
import { auth } from './firebase';

function resolveBaseUrl(): string {
  // Browser requests use NEXT_PUBLIC_API_URL if explicitly set for a real remote host,
  // otherwise same-origin '/api' (routed by vercel.json in production or next.config.ts locally).
  if (typeof window !== 'undefined') {
    const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
    if (configured) {
      const isLocalTarget = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(configured);
      const isLocalHost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
      if (!isLocalTarget || isLocalHost) {
        return configured;
      }
    }
    return '/api';
  }

  // Server-side calls use Vercel's runtime service binding URL when available
  if (process.env.BACKEND_URL) {
    return `${process.env.BACKEND_URL.replace(/\/$/, '')}/api`;
  }

  return process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api';
}

const BASE_URL = resolveBaseUrl();

export const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use(
  async (config: InternalAxiosRequestConfig) => {
    const user = auth?.currentUser;
    if (user) {
      const token = await user.getIdToken();
      config.headers.Authorization = `Bearer ${token}`;
      config.headers['X-User-Id'] = user.uid;
    }
    return config;
  },
  (error: AxiosError) => {
    return Promise.reject(error);
  }
);

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      // Handle unauthorized access (e.g., redirect to login)
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent('unauthorized'));
      }
    }
    if (error.response?.status === 403) {
      // Handle forbidden access
      console.error("Access forbidden: ", error.response.data);
    }
    return Promise.reject(error);
  }
);
