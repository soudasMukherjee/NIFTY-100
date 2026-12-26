import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { AppProvider, useApp } from './context/AppContext';
import { BasketPage } from './pages/BasketPage';
import { CompanyPage } from './pages/CompanyPage';
import { ComparePage } from './pages/ComparePage';
import { DashboardPage } from './pages/DashboardPage';
import { HistoryPage } from './pages/HistoryPage';
import { LiveMarketPage } from './pages/LiveMarketPage';
import { LoginPage } from './pages/LoginPage';
import { MarketOverviewPage } from './pages/MarketOverviewPage';
import { AboutPage, HelpPage, ProfilePage } from './pages/ProfilePages';
import { SavedPage } from './pages/SavedPage';
import { ScreenerPage } from './pages/ScreenerPage';
import { SectorsPage } from './pages/SectorsPage';
import { StocksPage } from './pages/StocksPage';

const ProtectedLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, authChecked, toast } = useApp();
  if (!authChecked) {
    return <div className="min-h-screen flex items-center justify-center text-sm font-mono">Loading...</div>;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 dark:bg-[#0b0f17] dark:text-slate-100">
      <Navbar />
      <main className="flex-1 max-w-[1800px] w-full mx-auto px-4 sm:px-6 py-6">{children}</main>
      {toast && (
        <div className="fixed bottom-4 right-4 z-50 bg-slate-900 text-white border border-emerald-500/40 px-4 py-2.5 rounded shadow-xl text-xs font-medium">
          {toast}
        </div>
      )}
    </div>
  );
};

const LoginGuard: React.FC = () => {
  const { user, authChecked } = useApp();
  if (!authChecked) return null;
  if (user) return <Navigate to="/" replace />;
  return <LoginPage />;
};

export const App: React.FC = () => {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginGuard />} />
          <Route path="/" element={<ProtectedLayout><DashboardPage /></ProtectedLayout>} />
          <Route path="/live" element={<ProtectedLayout><LiveMarketPage /></ProtectedLayout>} />
          <Route path="/market" element={<ProtectedLayout><MarketOverviewPage /></ProtectedLayout>} />
          <Route path="/stocks" element={<ProtectedLayout><StocksPage /></ProtectedLayout>} />
          <Route path="/company/:ticker" element={<ProtectedLayout><CompanyPage /></ProtectedLayout>} />
          <Route path="/screener" element={<ProtectedLayout><ScreenerPage /></ProtectedLayout>} />
          <Route path="/compare" element={<ProtectedLayout><ComparePage /></ProtectedLayout>} />
          <Route path="/sectors" element={<ProtectedLayout><SectorsPage /></ProtectedLayout>} />
          <Route path="/basket" element={<ProtectedLayout><BasketPage /></ProtectedLayout>} />
          <Route path="/saved" element={<ProtectedLayout><SavedPage /></ProtectedLayout>} />
          <Route path="/history" element={<ProtectedLayout><HistoryPage /></ProtectedLayout>} />
          <Route path="/profile" element={<ProtectedLayout><ProfilePage /></ProtectedLayout>} />
          <Route path="/settings" element={<ProtectedLayout><ProfilePage /></ProtectedLayout>} />
          <Route path="/help" element={<ProtectedLayout><HelpPage /></ProtectedLayout>} />
          <Route path="/about" element={<ProtectedLayout><AboutPage /></ProtectedLayout>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
};

export default App;
