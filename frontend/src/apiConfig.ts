export const API_BASE: string = (import.meta as any).env?.VITE_API_BASE_URL ?? ((import.meta as any).env?.DEV ? 'http://localhost:8000' : '');
export const PUBLIC_DEMO = (import.meta as any).env?.VITE_PUBLIC_DEMO === 'true';
