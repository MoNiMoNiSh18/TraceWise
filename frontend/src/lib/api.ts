import axios from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

// Kept only in JavaScript memory. Never persisted in browser storage.
let currentApiKey: string | null = null;

export function setApiKey(key: string) {
  currentApiKey = key;
}

export function clearApiKey() {
  currentApiKey = null;
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Attach the key only when one has been supplied.
api.interceptors.request.use((config) => {
  if (currentApiKey) {
    config.headers.set("X-API-Key", currentApiKey);
  }

  return config;
});

export const healthApi = {
  check: async () => {
    const response = await api.get("/health");
    return response.data;
  },
};
