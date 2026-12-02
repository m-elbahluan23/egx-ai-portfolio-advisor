// API base URL.
// - With `npm run dev` on port 3000, call the API directly on port 8000.
// - When served by Nginx (port 8080), use a relative path: Nginx forwards /api to the API container.
export const getApiUrl = () => {
  if (typeof window !== 'undefined' && window.location.port === '3000') {
    return 'http://localhost:8000';
  }
  return '';
};

export const API_URL = getApiUrl();
