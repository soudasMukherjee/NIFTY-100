import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Search } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { formatCr, formatINR, formatNum } from '../utils/format';

export const StocksPage: React.FC = () => {
  const { companies } = useApp();
  const [query, setQuery] = useState('');
  const [sector, setSector] = useState('ALL');
  const [sortKey, setSortKey] = useState<'market_cap_crore' | 'composite_score' | 'roe_pct'>('market_cap_crore');
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const sectors = Array.from(new Set(companies.map(c => c.sector).filter(Boolean))).sort();

  const list = companies
    .filter(c => {
      if (sector !== 'ALL' && c.sector !== sector) return false;
      if (
        query.trim() &&
        !c.company_id.toLowerCase().includes(query.toLowerCase()) &&
        !c.company_name.toLowerCase().includes(query.toLowerCase())
      ) {
        return false;
      }
      return true;
    })
    .sort((a, b) => ((b as any)[sortKey] ?? -999999) - ((a as any)[sortKey] ?? -999999));

  const totalPages = Math.max(1, Math.ceil(list.length / pageSize));
  const paged = list.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">NIFTY 100 Company Explorer & Financial Statements</h1>
          <p className="text-xs text-slate-500">Click any company to open full P&L, Balance Sheet, Cash Flow & Ratios</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="flex items-center bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5">
            <Search className="w-3.5 h-3.5 text-slate-400 mr-2" />
            <input
              type="text"
              value={query}
              onChange={e => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Filter by name or ticker..."
              className="bg-transparent focus:outline-none w-44"
            />
          </div>
          <select
            value={sector}
            onChange={e => {
              setSector(e.target.value);
              setPage(1);
            }}
            className="bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5"
          >
            <option value="ALL">All Sectors</option>
            {sectors.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
          <select
            value={sortKey}
            onChange={e => setSortKey(e.target.value as any)}
            className="bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5"
          >
            <option value="market_cap_crore">Sort: Market Cap</option>
            <option value="composite_score">Sort: Quality Score</option>
            <option value="roe_pct">Sort: ROE %</option>
          </select>
        </div>
      </div>

      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg overflow-x-auto">
        <table className="w-full text-xs font-mono text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#0d121c] text-slate-500">
              <th className="py-2.5 px-4">Ticker</th>
              <th className="py-2.5 px-3">Company</th>
              <th className="py-2.5 px-3">Sector</th>
              <th className="py-2.5 px-3 text-right">Price (sample data if DB)</th>
              <th className="py-2.5 px-3 text-right">MCap (sample data)</th>
              <th className="py-2.5 px-3 text-right">P/E (sample data)</th>
              <th className="py-2.5 px-3 text-right">ROE %</th>
              <th className="py-2.5 px-4 text-right">Quality</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {paged.map(c => (
              <tr key={c.company_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="py-2.5 px-4 font-bold">
                  <Link to={`/company/${c.company_id}`} className="text-emerald-600 dark:text-emerald-400 hover:underline">
                    {c.company_id}
                  </Link>
                </td>
                <td className="py-2.5 px-3 font-sans">{c.company_name}</td>
                <td className="py-2.5 px-3 font-sans text-slate-500">{c.sector}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatINR(c.price)}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatCr(c.market_cap_crore)}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatNum(c.pe_ratio, 'x')}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatNum(c.roe_pct, '%')}</td>
                <td className="py-2.5 px-4 text-right font-bold tabular-nums">{formatNum(c.composite_score)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="p-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
          <span>Showing {paged.length} of {list.length}</span>
          <div className="flex gap-2">
            <button disabled={page <= 1} onClick={() => setPage(p => p - 1)} className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40">Prev</button>
            <button disabled={page >= totalPages} onClick={() => setPage(p => p + 1)} className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40">Next</button>
          </div>
        </div>
      </div>
    </div>
  );
};
