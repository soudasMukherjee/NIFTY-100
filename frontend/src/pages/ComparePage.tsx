import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Plus, X } from 'lucide-react';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import { formatCr, formatINR, formatNum } from '../utils/format';

export const ComparePage: React.FC = () => {
  const { companies } = useApp();
  const [searchParams] = useSearchParams();

  const initialTickers = (searchParams.get('tickers') || 'RELIANCE,TCS,HDFCBANK')
    .split(',')
    .map(t => t.trim().toUpperCase())
    .filter(Boolean);

  const [selected, setSelected] = useState<string[]>(initialTickers.length ? initialTickers : ['RELIANCE', 'TCS']);
  const [picker, setPicker] = useState('');
  const [data, setData] = useState<any[]>([]);

  useEffect(() => {
    if (!selected.length) {
      setData([]);
      return;
    }
    api.getCompare(selected).then(d => setData(d.companies || [])).catch(() => {});
  }, [selected]);

  const addTicker = (sym: string) => {
    if (!sym || selected.includes(sym) || selected.length >= 6) return;
    setSelected([...selected, sym]);
    setPicker('');
  };

  const removeTicker = (sym: string) => {
    setSelected(selected.filter(t => t !== sym));
  };

  const rows: { label: string; fn: (c: any) => string }[] = [
    { label: 'Sector', fn: c => c.sector || 'Data unavailable' },
    { label: 'Latest Price', fn: c => c.price != null ? `${formatINR(c.price)}${c.price_source !== 'live' ? ' (sample data)' : ''}` : 'Data unavailable' },
    { label: 'Latest FY', fn: c => (c.year ? String(c.year) : 'Data unavailable') },
    { label: 'Revenue', fn: c => formatCr(c.revenue) },
    { label: 'EBITDA (Computed)', fn: c => formatCr(c.ebitda) },
    { label: 'Net Profit', fn: c => formatCr(c.net_profit) },
    { label: 'EPS', fn: c => formatINR(c.eps) },
    { label: 'ROE', fn: c => formatNum(c.roe_pct, '%') },
    { label: 'ROCE', fn: c => formatNum(c.roce_pct, '%') },
    { label: 'P/E Ratio (sample data)', fn: c => formatNum(c.pe_ratio, 'x') },
    { label: 'P/B Ratio (sample data)', fn: c => formatNum(c.pb_ratio, 'x') },
    { label: 'Debt-to-Equity', fn: c => formatNum(c.debt_to_equity) },
    { label: 'Operating Margin', fn: c => formatNum(c.opm_pct, '%') },
    { label: 'Net Profit Margin', fn: c => formatNum(c.npm_pct, '%') },
    { label: '5Y Revenue CAGR', fn: c => formatNum(c.revenue_cagr_5yr, '%') },
    { label: '5Y PAT CAGR', fn: c => formatNum(c.pat_cagr_5yr, '%') },
    { label: 'Total Assets', fn: c => formatCr(c.total_assets) },
    { label: 'Total Liabilities', fn: c => formatCr(c.total_liabilities) },
    { label: 'Quality Score', fn: c => formatNum(c.composite_score) },
  ];

  return (
    <div className="space-y-5">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">Compare Stocks Side by Side</h1>
            <p className="text-xs text-slate-500">Select 2 to 6 NIFTY 100 companies</p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={picker}
              onChange={e => addTicker(e.target.value)}
              className="bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-3 py-1.5 text-xs"
            >
              <option value="">+ Add company...</option>
              {companies
                .filter(c => !selected.includes(c.company_id))
                .map(c => (
                  <option key={c.company_id} value={c.company_id}>
                    {c.company_id} — {c.company_name}
                  </option>
                ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {selected.map(t => (
            <span key={t} className="inline-flex items-center gap-1.5 px-3 py-1 rounded bg-emerald-500/10 border border-emerald-500/30 text-emerald-500 font-mono text-xs">
              {t}
              <button onClick={() => removeTicker(t)} className="hover:text-rose-500">
                <X className="w-3.5 h-3.5" />
              </button>
            </span>
          ))}
        </div>
      </div>

      {data.length > 0 && (
        <>
          <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5">
            <h2 className="text-sm font-semibold mb-3">Revenue vs Net Profit Comparison (₹ Cr)</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis dataKey="company_id" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Legend />
                  <Bar dataKey="revenue" name="Revenue (₹Cr)" fill="#0ea5e9" />
                  <Bar dataKey="net_profit" name="Net Profit (₹Cr)" fill="#10b981" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#0d121c]">
                  <th className="py-2.5 px-4 text-slate-500">Metric</th>
                  {data.map(c => (
                    <th key={c.company_id} className="py-2.5 px-4 font-mono">
                      <Link to={`/company/${c.company_id}`} className="text-emerald-500 hover:underline">
                        {c.company_id}
                      </Link>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {rows.map(r => (
                  <tr key={r.label} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2 px-4 font-medium text-slate-600 dark:text-slate-300">{r.label}</td>
                    {data.map(c => (
                      <td key={c.company_id + r.label} className="py-2 px-4 font-mono tabular-nums">
                        {r.fn(c)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
};
