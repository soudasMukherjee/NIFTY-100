import React from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, Trash2 } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { formatINR, formatNum, formatShortTime } from '../utils/format';

export const SavedPage: React.FC = () => {
  const { saved, toggleSaveStock } = useApp();

  return (
    <div className="space-y-5">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5">
        <h1 className="text-xl font-bold flex items-center gap-2">
          <Bookmark className="w-5 h-5 text-amber-500" /> Saved Stocks & Analysis ({saved.length})
        </h1>
        <p className="text-xs text-slate-500">Companies bookmarked from their analysis pages</p>
      </div>

      {saved.length === 0 ? (
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-10 text-center text-sm text-slate-500">
          No saved stocks yet. Click "Save Analysis" on any company page.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {saved.map(item => (
            <div key={item.company_id} className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-2.5">
              <div className="flex items-start justify-between">
                <div>
                  <Link to={`/company/${item.company_id}`} className="font-mono font-bold text-sm text-emerald-500 hover:underline">
                    {item.company_id}
                  </Link>
                  <div className="text-xs text-slate-500">{item.company_name}</div>
                  <div className="text-[11px] text-slate-400">Saved {formatShortTime(item.saved_at)}</div>
                </div>
                <button onClick={() => toggleSaveStock(item.company_id, true)} className="text-slate-400 hover:text-rose-500">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
              <div className="flex justify-between text-xs font-mono pt-2 border-t border-slate-100 dark:border-slate-800">
                <span>Price: {formatINR(item.price)}</span>
                <span>ROE: {formatNum(item.return_on_equity_pct, '%')}</span>
                <span>Score: {formatNum(item.composite_quality_score)}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
