const fromEnv = import.meta.env.VITE_API_URL as string | undefined

// The backend. Override with VITE_API_URL in a .env file if you run it elsewhere.
export const API_URL = (fromEnv || 'http://127.0.0.1:8000').replace(/\/+$/, '')