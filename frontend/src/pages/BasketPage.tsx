import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { GitCompare, ShoppingCart, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import { formatCr, formatINR, formatNum, formatShortTime } from '../utils/format';

export const BasketPage: React.FC = () => {
  const { basket, removeFromBasket, refreshUserCollections, showToast } = useApp();
  const navigate = useNavigate();

  const handleClear = async () => {
    await api.clearBasket();
    await refreshUserCollections();
    showToast('My Stock Basket cleared');
  };

  return (
    <div className="space-y-5">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <ShoppingCart className="w-5 h-5 text-emerald-500" /> My Stock Basket ({basket.length})
          </h1>
          <p className="text-xs text-slate-500">Research basket for comparing shortlisted NIFTY 100 companies (not a trading/order cart)</p>
        </div>
        <div className="flex items-center gap-2">
          {basket.length >= 2 && (
            <button
              onClick={() => navigate(`/compare?tickers=${basket.map(b => b.company_id).join(',')}`)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-emerald-600 text-white text-xs font-semibold"
            >
              <GitCompare className="w-3.5 h-3.5" /> Compare All Added
            </button>
          )}
          {basket.length > 0 && (
            <button
              onClick={handleClear}
              className="px-3 py-2 rounded border border-rose-500/40 text-rose-500 text-xs"
            >
              Clear Basket
            </button>
          )}
        </div>
      </div>

      {basket.length === 0 ? (
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-10 text-center space-y-2">
          <div className="text-sm text-slate-400">Your research basket is empty.</div>
          <Link to="/stocks" className="inline-block text-xs text-emerald-500 hover:underline">
            Browse NIFTY 100 Companies →
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {basket.map(item => (
            <div key={item.company_id} className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-mono font-bold text-sm">{item.company_id}</div>
                  <div className="text-xs text-slate-500">{item.company_name}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">{item.broad_sector} • Added {formatShortTime(item.added_at)}</div>
                </div>
                <button onClick={() => removeFromBasket(item.company_id)} className="text-slate-400 hover:text-rose-500">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs font-mono pt-2 border-t border-slate-100 dark:border-slate-800">
                <div>Price: <span className="font-semibold">{formatINR(item.price)}</span></div>
                <div>P/E (sample data): <span className="font-semibold">{formatNum(item.pe_ratio, 'x')}</span></div>
                <div>ROE: <span className="font-semibold">{formatNum(item.return_on_equity_pct, '%')}</span></div>
                <div>MCap (sample data): <span className="font-semibold">{formatCr(item.market_cap_crore)}</span></div>
              </div>
              <Link
                to={`/company/${item.company_id}`}
                className="block text-center py-1.5 rounded bg-slate-100 dark:bg-slate-800 hover:bg-emerald-600 hover:text-white text-xs font-medium transition-colors"
              >
                Open Quick Analysis
              </Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
