import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import { IndexQuote } from '../types';
import { formatINR } from '../utils/format';

export const MarketOverviewPage: React.FC = () => {
  const { companies, market, istClock, refreshCompanies, showToast } = useApp();
  const [indices, setIndices] = useState<IndexQuote[]>([]);
  const [syncing, setSyncing] = useState(false);

  const loadIndices = () => {
    api.getIndices().then(d => setIndices(d.indices || [])).catch(() => {});
  };

  useEffect(() => {
    loadIndices();
  }, []);

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await api.refreshMarket();
      await refreshCompanies();
      loadIndices();
      showToast(`Market synced (${res.live_count} live quotes)`);
    } finally {
      setSyncing(false);
    }
  };

  const livePool = companies.filter(c => c.price_source === 'live' && c.change_pct != null);
  const withChange = [...(livePool.length > 0 ? livePool : companies.filter(c => c.change_pct != null))].sort(
    (a, b) => (b.change_pct || 0) - (a.change_pct || 0)
  );
  const gainers = withChange.slice(0, 10);
  const losers = [...withChange].reverse().slice(0, 10);

  return (
    <div className="space-y-5">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">Market Overview</h1>
          <p className="text-xs text-slate-500">
            Session: <span className="font-mono font-semibold">{market?.label || 'MARKET CLOSED'}</span> • IST: <span className="font-mono tabular-nums">{istClock}</span>
          </p>
        </div>
        <button
          onClick={handleSync}
          disabled={syncing}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-emerald-600 text-white text-xs font-semibold disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} /> Sync Market Data
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {indices.map(idx => (
          <div key={idx.id} className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold">{idx.name}</span>
              <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-400">
                {idx.status}
              </span>
            </div>
            <div className="mt-2 font-mono text-2xl font-bold tabular-nums">
              {idx.price != null ? idx.price.toLocaleString('en-IN') : 'Data unavailable'}
            </div>
            {idx.change_pct != null && (
              <div className={`text-xs font-mono mt-1 tabular-nums ${(idx.change_pct || 0) >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                {(idx.change_pct || 0) >= 0 ? '+' : ''}{idx.change?.toFixed(2)} ({idx.change_pct?.toFixed(2)}%)
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4">
          <h2 className="text-sm font-semibold text-emerald-500 mb-3">Top 10 Gainers</h2>
          <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs font-mono">
            {gainers.map(c => (
              <Link key={c.company_id} to={`/company/${c.company_id}`} className="flex justify-between py-2 hover:bg-slate-50 dark:hover:bg-slate-800/40 px-2 rounded">
                <span><strong>{c.company_id}</strong> <span className="font-sans text-slate-500 ml-1">{c.company_name}</span></span>
                <span className="text-emerald-500 tabular-nums">{formatINR(c.price)} (+{c.change_pct?.toFixed(2)}%)</span>
              </Link>
            ))}
          </div>
        </div>
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4">
          <h2 className="text-sm font-semibold text-rose-500 mb-3">Top 10 Losers</h2>
          <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs font-mono">
            {losers.map(c => (
              <Link key={c.company_id} to={`/company/${c.company_id}`} className="flex justify-between py-2 hover:bg-slate-50 dark:hover:bg-slate-800/40 px-2 rounded">
                <span><strong>{c.company_id}</strong> <span className="font-sans text-slate-500 ml-1">{c.company_name}</span></span>
                <span className="text-rose-500 tabular-nums">{formatINR(c.price)} ({c.change_pct?.toFixed(2)}%)</span>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
