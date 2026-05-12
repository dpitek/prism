import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'react-hot-toast';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Connections from './pages/Connections';
import Scans from './pages/Scans';
import Reports from './pages/Reports';
import Rules from './pages/Rules';
import Settings from './pages/Settings';
import Login from './pages/Login';
import SetupWizard from './pages/SetupWizard';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 30_000 },
  },
});

/**
 * Decode JWT payload without verification (client-side only — just to read claims).
 * Actual verification happens server-side on every API call.
 */
function getTokenPayload() {
  try {
    const token = localStorage.getItem('prism_token');
    if (!token) return null;
    const [, payload] = token.split('.');
    return JSON.parse(atob(payload.replace(/-/g, '+').replace(/_/g, '/')));
  } catch {
    return null;
  }
}

function ProtectedRoute({ children }) {
  const location = useLocation();
  const token = localStorage.getItem('prism_token');

  if (!token) return <Navigate to="/login" state={{ from: location }} replace />;

  // Failsafe: if token has setup flag set and user somehow bypassed Login.jsx redirect
  const payload = getTokenPayload();
  if (payload?.setup) {
    return <Navigate to="/setup" replace />;
  }

  return children;
}

function SetupRoute() {
  const token = localStorage.getItem('prism_token');
  if (!token) return <Navigate to="/login" replace />;
  // If setup is already complete, go home
  const payload = getTokenPayload();
  if (payload && !payload.setup) return <Navigate to="/" replace />;
  return <SetupWizard />;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          {/* Public */}
          <Route path="/login" element={<Login />} />

          {/* First-login setup wizard — needs token, no Layout */}
          <Route path="/setup" element={<SetupRoute />} />

          {/* Protected — wrapped in Layout */}
          <Route
            path="/*"
            element={
              <ProtectedRoute>
                <Layout>
                  <Routes>
                    <Route path="/" element={<Dashboard />} />
                    <Route path="/connections" element={<Connections />} />
                    <Route path="/scans" element={<Scans />} />
                    <Route path="/reports" element={<Reports />} />
                    <Route path="/reports/:scanId" element={<Reports />} />
                    <Route path="/rules" element={<Rules />} />
                    <Route path="/settings" element={<Settings />} />
                  </Routes>
                </Layout>
              </ProtectedRoute>
            }
          />
        </Routes>
      </BrowserRouter>
      <Toaster
        position="top-right"
        toastOptions={{
          style: { background: '#1a2e45', color: '#fff', border: '1px solid rgba(255,255,255,0.08)', fontSize: 13 },
        }}
      />
    </QueryClientProvider>
  );
}
