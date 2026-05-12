import axios from 'axios';

// Empty baseURL — all requests use Vite's proxy (/api/*, /auth/*, /health)
// Proxy config in vite.config.js routes to the backend over HTTP internally.
// The browser only ever sees HTTPS (no mixed-content issues).
const client = axios.create({ baseURL: '' });

// Attach JWT from localStorage on every request
client.interceptors.request.use((config) => {
  const token = localStorage.getItem('prism_token');
  if (token) {
    config.headers['Authorization'] = `Bearer ${token}`;
  }
  return config;
});

// On 401, clear token and redirect to login
client.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('prism_token');
      localStorage.removeItem('prism_user');
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login';
      }
    }
    return Promise.reject(err);
  }
);

export default client;
