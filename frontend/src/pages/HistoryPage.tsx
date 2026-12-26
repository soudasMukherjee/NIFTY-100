import React from 'react';
import { Link } from 'react-router-dom';
import { Clock, Trash2 } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { formatINR, formatShortTime } from '../utils/format';

export const HistoryPage: React.FC = () => {
  const { history, removeHistory, clearHistory } = useApp();

  return (
    <div className="space-y-5">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Clock className="w-5 h-5 text-emerald-500" /> Recently Viewed Stocks ({history.length})
          </h1>
          <p className="text-xs text-slate-500">Automatically recorded without duplicates whenever you open a company page</p>
        </div>
        {history.length > 0 && (
          <button onClick={clearHistory} className="px-3 py-1.5 rounded border border-rose-500/40 text-rose-500 text-xs">
            Clear All History
          </button>
        )}
      </div>

      {history.length === 0 ? (
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-10 text-center text-sm text-slate-500">
          No recently viewed stocks yet.
        </div>
      ) : (
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg divide-y divide-slate-100 dark:divide-slate-800">
          {history.map(h => (
            <div key={h.company_id} className="p-4 flex items-center justify-between gap-4">
              <Link to={`/company/${h.company_id}`} className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-bold text-sm text-emerald-600 dark:text-emerald-400">{h.company_id}</span>
                  <span className="text-sm font-medium truncate">{h.company_name}</span>
                  {h.sector && <span className="text-xs text-slate-400">• {h.sector}</span>}
                </div>
                <div className="text-xs text-slate-400 mt-0.5">
                  Last viewed: {formatShortTime(h.viewed_at)} • Section: {h.last_section || 'overview'}
                </div>
              </Link>
              <div className="flex items-center gap-4">
                <span className="font-mono text-xs tabular-nums">{formatINR(h.price)}</span>
                <button onClick={() => removeHistory(h.company_id)} className="text-slate-400 hover:text-rose-500">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
