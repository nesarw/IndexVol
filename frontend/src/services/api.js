/**
 * API Service for backend communication
 */

import axios from 'axios';

// Use environment variable for production, fallback to proxy for development
// In production: VITE_API_URL points directly to backend (e.g., https://indexvol-backend.onrender.com)
// In development: /api proxy is used and Vite rewrites it to backend
const getApiBaseUrl = () => {
    const envUrl = import.meta.env.VITE_API_URL;
    if (envUrl) {
        // Remove trailing slash if present to avoid double slashes
        return envUrl.endsWith('/') ? envUrl.slice(0, -1) : envUrl;
    }
    return '/api';
};
const API_BASE_URL = getApiBaseUrl();

// Create axios instance
const api = axios.create({
    baseURL: API_BASE_URL,
    timeout: 30000,
    headers: {
        'Content-Type': 'application/json',
    },
});

// Response interceptor for error handling
api.interceptors.response.use(
    (response) => response,
    (error) => {
        console.error('API Error:', error);
        return Promise.reject(error);
    }
);

// ============= Instruments =============

export const getInstruments = async () => {
    const response = await api.get('/instruments');
    return response.data;
};

export const getInstrument = async (symbol) => {
    const response = await api.get(`/instruments/${symbol}`);
    return response.data;
};

// ============= Data Ingestion =============

export const ingestData = async (symbol = 'NIFTY') => {
    const response = await api.post('/ingest', { symbol });
    return response.data;
};

export const ingestAllData = async () => {
    const response = await api.post('/ingest/all');
    return response.data;
};

export const ingestOffline = async (dateStr) => {
    // Ingestion can take a long time (download, clean, compute IV, build surfaces)
    // Use a 5-minute timeout for this specific operation
    const response = await api.post(`/ingest/offline?date_str=${dateStr}`, null, {
        timeout: 300000 // 5 minutes
    });
    return response.data;
};

export const startReplay = async (dateStr, speed = 1.0) => {
    const response = await api.post(`/replay/start?date_str=${dateStr}&speed=${speed}`);
    return response.data;
};

export const stopReplay = async () => {
    const response = await api.post('/replay/stop');
    return response.data;
};

// ============= Options Data =============

export const getRawOptions = async (params = {}) => {
    const response = await api.get('/options/raw', { params });
    return response.data;
};

export const getCleanOptions = async (params = {}) => {
    const response = await api.get('/options/clean', { params });
    return response.data;
};

// ============= IV & Greeks =============

export const getIVGreeks = async (params = {}) => {
    const response = await api.get('/iv', { params });
    return response.data;
};

// ============= Volatility Smile =============

export const getVolatilitySmile = async (symbol = 'NIFTY', expiry = null) => {
    const params = { symbol };
    if (expiry) params.expiry = expiry;
    const response = await api.get('/smile', { params });
    return response.data;
};

// ============= Volatility Surface =============

export const getVolatilitySurface = async (symbol = 'NIFTY') => {
    const response = await api.get('/surface', { params: { symbol } });
    return response.data;
};

// ============= Analytics =============

export const getATMTermStructure = async (symbol = 'NIFTY') => {
    const response = await api.get('/analytics/atm', { params: { symbol } });
    return response.data;
};

export const getSkewMetrics = async (symbol = 'NIFTY') => {
    const response = await api.get('/analytics/skew', { params: { symbol } });
    return response.data;
};

export const getVolRegime = async (symbol = 'NIFTY') => {
    const response = await api.get('/analytics/regime', { params: { symbol } });
    return response.data;
};

// ============= Processing =============

export const runCleaning = async (symbol = 'NIFTY') => {
    const response = await api.post('/process/clean', null, { params: { symbol } });
    return response.data;
};

export const computeIVGreeks = async () => {
    const response = await api.post('/process/iv');
    return response.data;
};

export const buildSurface = async (symbol = 'NIFTY') => {
    const response = await api.post('/process/surface', null, { params: { symbol } });
    return response.data;
};

// ============= Data Info =============

export const getDataInfo = async () => {
    const response = await api.get('/data-info');
    return response.data;
};

// ============= Health =============

export const healthCheck = async () => {
    const response = await api.get('/health');
    return response.data;
};

export default api;
