import React from 'react';
import { Link } from 'react-router-dom';
import { useApp } from '../context/AppContext';

export const ProfilePage: React.FC = () => {
  const { user, theme, toggleTheme, history, basket, saved } = useApp();

  return (
    <div className="space-y-5 max-w-4xl">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-6 flex items-center gap-4">
        {user?.avatar_url ? (
          <img src={user.avatar_url} alt={user.full_name} className="w-16 h-16 rounded-full object-cover" />
        ) : (
          <div className="w-16 h-16 rounded-full bg-emerald-600 text-white text-xl font-bold flex items-center justify-center">
            {(user?.full_name || 'U')[0].toUpperCase()}
          </div>
        )}
        <div>
          <h1 className="text-xl font-bold">{user?.full_name}</h1>
          <div className="text-sm text-slate-500">{user?.email}</div>
          <div className="text-xs font-mono text-slate-400 mt-1">Auth Provider: {user?.auth_provider}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Link to="/history" className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 hover:border-emerald-500/50">
          <div className="text-xs text-slate-500">Recently Viewed</div>
          <div className="text-2xl font-bold font-mono mt-1">{history.length}</div>
        </Link>
        <Link to="/basket" className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 hover:border-emerald-500/50">
          <div className="text-xs text-slate-500">My Stock Basket</div>
          <div className="text-2xl font-bold font-mono mt-1">{basket.length}</div>
        </Link>
        <Link to="/saved" className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 hover:border-emerald-500/50">
          <div className="text-xs text-slate-500">Saved Analysis</div>
          <div className="text-2xl font-bold font-mono mt-1">{saved.length}</div>
        </Link>
      </div>

      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 flex items-center justify-between">
        <div>
          <div className="font-semibold text-sm">Interface Theme</div>
          <div className="text-xs text-slate-500">Current mode: {theme === 'dark' ? 'Dark' : 'Light'}</div>
        </div>
        <button onClick={toggleTheme} className="px-4 py-2 rounded bg-emerald-600 text-white text-xs font-semibold">
          Switch to {theme === 'dark' ? 'Light' : 'Dark'} Mode
        </button>
      </div>
    </div>
  );
};

export const HelpPage: React.FC = () => (
  <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-6 max-w-3xl space-y-3 text-sm">
    <h1 className="text-xl font-bold">Help & Support</h1>
    <p className="text-slate-600 dark:text-slate-400">
      Use the global search bar or Dashboard to open any NIFTY 100 company's financial statements, ratios, and health analysis.
      Your recently viewed stocks, saved analysis, and research basket are persisted per user account in SQLite.
    </p>
    <p className="text-xs text-slate-500">
      Note: Current Ratio, Quick Ratio, and Quarterly Statements are marked as unavailable where the source Excel dataset does not include them.
    </p>
  </div>
);

export const AboutPage: React.FC = () => (
  <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-6 max-w-3xl space-y-3 text-sm">
    <h1 className="text-xl font-bold">About NIFTY 100 – Financial Intelligence</h1>
    <p className="text-slate-600 dark:text-slate-400">
      Built on the NIFTY-100 ETL pipeline, SQLite database (92 companies, 2011–2024 annual financials), Composite Quality Score engine,
      and FastAPI + React + TypeScript + Recharts + Tailwind CSS.
    </p>
    <p className="text-xs text-slate-500">
      Data Sources: Core historical financial statements from project Excel workbooks (`data/core/*.xlsx`), live NSE/Yahoo Finance quotes when connected, and sample data disclaimers on `stock_prices.xlsx` & `market_cap.xlsx`. Last-updated timestamp is shown live on the Dashboard and Company pages.
    </p>
  </div>
);
