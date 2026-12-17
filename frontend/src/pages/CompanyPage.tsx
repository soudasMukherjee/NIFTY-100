import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ArrowLeft, Bookmark, Check, Download, GitCompare, ShoppingCart } from 'lucide-react';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import { formatCr, formatINR, formatNum } from '../utils/format';

type TabKey = 'pl' | 'bs' | 'cf' | 'ratios' | 'history' | 'health';

export const CompanyPage: React.FC = () => {
  const { ticker } = useParams<{ ticker: string }>();
  const navigate = useNavigate();
  const { recordView, addToBasket, removeFromBasket, basket, saved, toggleSaveStock } = useApp();

  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<TabKey>('pl');
  const [chartMode, setChartMode] = useState<'bar' | 'line'>('bar');

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    setError(null);
    api
      .getCompanyFull(ticker)
      .then(res => {
        setData(res);
        recordView(ticker, 'overview');
      })
      .catch(err => setError(err.message || 'Failed to load company data'))
      .finally(() => setLoading(false));
  }, [ticker, recordView]);

  if (loading) {
    return (
      <div className="p-10 text-center text-sm text-slate-400 font-mono">
        Loading financial intelligence for {ticker}...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="bg-white dark:bg-[#111724] border border-rose-500/40 rounded-lg p-6 text-center space-y-3">
        <div className="text-rose-500 font-semibold">{error || 'Company not found'}</div>
        <Link to="/" className="inline-block text-xs text-emerald-500 hover:underline">
          ← Back to Dashboard
        </Link>
      </div>
    );
  }

  const c = data.company;
  const s = data.summary || {};
  const q = data.quote || {};
  const pl: any[] = data.profit_and_loss || [];
  const annualPl = pl.filter(r => r.period_type === 'ANNUAL');
  const bs: any[] = data.balance_sheet || [];
  const cf: any[] = data.cash_flow || [];
  const ratios: any[] = data.financial_ratios || [];
  const mcapHist: any[] = data.market_cap_history || [];
  const latestRatio = ratios[ratios.length - 1] || {};
  const latestMcap = mcapHist[mcapHist.length - 1] || {};
  const health = data.health_analysis || {};
  const validReports = (data.documents || []).filter((d: any) => {
    const u = typeof d?.annual_report_url === 'string' ? d.annual_report_url.trim() : '';
    return /^https?:\/\/[^/\s]+\.[^/\s]+/i.test(u);
  });

  const inBasket = basket.some(b => b.company_id === c.company_id);
  const isSaved = saved.some(sv => sv.company_id === c.company_id);

  const exportStatementCsv = (rows: any[], filename: string) => {
    if (!rows.length) return;
    const keys = Object.keys(rows[0]);
    const csv = [keys.join(','), ...rows.map(r => keys.map(k => JSON.stringify(r[k] ?? '')).join(','))].join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${c.company_id}_${filename}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const summaryCards = [
    { label: 'Revenue (Latest)', val: formatCr(s.revenue) },
    { label: 'Operating Profit', val: formatCr(s.operating_profit) },
    { label: 'EBITDA (Computed)', val: formatCr(s.ebitda) },
    { label: 'Net Profit', val: formatCr(s.net_profit) },
    { label: 'Total Assets', val: formatCr(s.total_assets) },
    { label: 'Total Liabilities', val: formatCr(s.total_liabilities) },
    { label: 'Total Equity', val: formatCr(s.total_equity) },
    { label: 'EPS', val: formatINR(s.eps) },
    { label: 'ROE', val: formatNum(s.roe_pct, '%') },
    { label: 'ROA (Computed)', val: formatNum(s.roa_pct, '%') },
    { label: 'Debt-to-Equity', val: formatNum(s.debt_to_equity) },
    { label: 'Market Cap (sample data)', val: formatCr(s.market_cap_crore) },
  ];

  const tabs: { key: TabKey; label: string }[] = [
    { key: 'pl', label: 'Profit & Loss' },
    { key: 'bs', label: 'Balance Sheet' },
    { key: 'cf', label: 'Cash Flow' },
    { key: 'ratios', label: 'Financial Ratios' },
    { key: 'history', label: 'Historical Performance' },
    { key: 'health', label: 'Financial Health Analysis' },
  ];

  return (
    <div className="space-y-6">
      {/* Company Header */}
      <section className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2.5 flex-wrap">
              <button
                onClick={() => navigate('/')}
                className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-emerald-500 mr-1"
              >
                <ArrowLeft className="w-3.5 h-3.5" /> Dashboard
              </button>
              <span className="font-mono text-xs px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-500 border border-emerald-500/20">
                {c.company_id}
              </span>
              <span className="text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                {c.sector || 'Sector unavailable'} {c.sub_sector ? `• ${c.sub_sector}` : ''}
              </span>
              {c.market_cap_category && (
                <span className="text-xs px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-500 border border-cyan-500/20">
                  {c.market_cap_category}
                </span>
              )}
              {c.index_weight_pct != null && (
                <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-300">
                  Weight: {formatNum(c.index_weight_pct, '%')}
                </span>
              )}
              {c.face_value != null && (
                <span className="text-xs font-mono text-slate-400">
                  FV: {formatINR(c.face_value)}
                </span>
              )}
              <span className="text-xs font-mono text-slate-400">
                Latest FY: {c.latest_year ?? 'N/A'} • Data: {annualPl.length}Y Annual
              </span>
            </div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{c.company_name}</h1>
            <div className="text-[11px] text-slate-400 font-mono">
              Data Source: {data.data_source || 'NIFTY-100 Core ETL (nifty100.db)'} • Last Updated: {data.last_updated || q.as_of || '--'}
            </div>
            {c.about && <p className="text-xs text-slate-500 dark:text-slate-400 max-w-4xl line-clamp-2">{c.about}</p>}
            {(c.website || c.nse_profile || c.bse_profile || c.chart_link) && (
              <div className="flex items-center gap-2 flex-wrap pt-0.5 text-[11px]">
                <span className="text-slate-400 font-semibold">Links:</span>
                {[
                  { label: 'Website', href: c.website },
                  { label: 'NSE', href: c.nse_profile },
                  { label: 'BSE', href: c.bse_profile },
                  { label: 'Chart', href: c.chart_link },
                ]
                  .filter(l => typeof l.href === 'string' && /^https?:\/\/[^/\s]+\.[^/\s]+/i.test(l.href.trim()))
                  .map(l => (
                    <a
                      key={l.label}
                      href={l.href}
                      target="_blank"
                      rel="noreferrer"
                      className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-sky-600 dark:text-sky-400 hover:underline font-mono"
                    >
                      {l.label}
                    </a>
                  ))}
              </div>
            )}
            {validReports.length > 0 && (
              <div className="flex items-center gap-1.5 flex-wrap pt-1 text-[11px]">
                <span className="text-slate-400 font-semibold">Annual Reports:</span>
                {validReports.slice(0, 6).map((d: any) => (
                  <a
                    key={d.year}
                    href={d.annual_report_url}
                    target="_blank"
                    rel="noreferrer"
                    className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-emerald-600 dark:text-emerald-400 hover:underline font-mono"
                  >
                    FY{d.year}
                  </a>
                ))}
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="mr-3 text-right">
              <div className="text-xl font-bold font-mono tabular-nums">{q.price != null ? formatINR(q.price) : 'Price unavailable'}</div>
              {q.change_pct != null && (
                <div className={`text-xs font-mono tabular-nums ${q.change_pct >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                  {q.change_pct >= 0 ? '+' : ''}{q.change_pct.toFixed(2)}% ({q.source === 'live' ? 'Live' : `sample data • As of ${q.as_of}`})
                </div>
              )}
              {q.source !== 'live' && (
                <span className="inline-block mt-0.5 text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-500 border border-amber-500/30">
                  sample data (stock_prices.xlsx)
                </span>
              )}
            </div>

            <button
              onClick={() => (inBasket ? removeFromBasket(c.company_id) : addToBasket(c.company_id))}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded text-xs font-semibold transition ${
                inBasket
                  ? 'bg-emerald-600/15 text-emerald-500 border border-emerald-500/40'
                  : 'bg-emerald-600 hover:bg-emerald-500 text-white'
              }`}
            >
              {inBasket ? <Check className="w-3.5 h-3.5" /> : <ShoppingCart className="w-3.5 h-3.5" />}
              {inBasket ? 'In Stock Basket' : 'Add to Cart'}
            </button>

            <button
              onClick={() => toggleSaveStock(c.company_id, isSaved)}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded text-xs font-semibold border transition ${
                isSaved
                  ? 'border-amber-500/50 bg-amber-500/10 text-amber-400'
                  : 'border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
            >
              <Bookmark className="w-3.5 h-3.5" />
              {isSaved ? 'Saved' : 'Save Analysis'}
            </button>

            <button
              onClick={() => navigate(`/compare?tickers=${c.company_id}`)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded text-xs font-semibold border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <GitCompare className="w-3.5 h-3.5" /> Compare
            </button>
          </div>
        </div>
      </section>

      {/* Financial Summary Cards */}
      <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {summaryCards.map(card => (
          <div key={card.label} className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-3">
            <div className="text-[11px] text-slate-500 dark:text-slate-400">{card.label}</div>
            <div className="text-sm font-bold font-mono mt-1 tabular-nums">{card.val}</div>
          </div>
        ))}
      </section>

      {/* Tabs */}
      <section className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
        <div className="px-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-1 overflow-x-auto py-2">
            {tabs.map(t => (
              <button
                key={t.key}
                onClick={() => {
                  setTab(t.key);
                  recordView(c.company_id, t.key);
                }}
                className={`px-3 py-1.5 rounded text-xs font-medium whitespace-nowrap transition ${
                  tab === t.key
                    ? 'bg-emerald-600 text-white'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2 py-2">
            <button
              onClick={() => setChartMode(m => (m === 'bar' ? 'line' : 'bar'))}
              className="text-xs px-2.5 py-1 rounded border border-slate-300 dark:border-slate-700"
            >
              Chart: {chartMode === 'bar' ? 'Bar' : 'Line'}
            </button>
            <button
              onClick={() => exportStatementCsv(tab === 'bs' ? bs : tab === 'cf' ? cf : annualPl, tab)}
              className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded border border-slate-300 dark:border-slate-700"
            >
              <Download className="w-3 h-3" /> CSV
            </button>
          </div>
        </div>

        <div className="p-5 space-y-6">
          {/* TAB 1: PROFIT & LOSS */}
          {tab === 'pl' && (
            <>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  {chartMode === 'bar' ? (
                    <BarChart data={annualPl}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                      <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                      <Legend />
                      <Bar dataKey="sales" name="Revenue (₹Cr)" fill="#0ea5e9" />
                      <Bar dataKey="ebitda_computed" name="EBITDA (₹Cr)" fill="#f59e0b" />
                      <Bar dataKey="net_profit" name="Net Profit (₹Cr)" fill="#10b981" />
                    </BarChart>
                  ) : (
                    <LineChart data={annualPl}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                      <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                      <Legend />
                      <Line type="monotone" dataKey="sales" name="Revenue (₹Cr)" stroke="#0ea5e9" strokeWidth={2} />
                      <Line type="monotone" dataKey="ebitda_computed" name="EBITDA (₹Cr)" stroke="#f59e0b" strokeWidth={2} />
                      <Line type="monotone" dataKey="net_profit" name="Net Profit (₹Cr)" stroke="#10b981" strokeWidth={2} />
                    </LineChart>
                  )}
                </ResponsiveContainer>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                      <th className="py-2 px-3">Year</th>
                      <th className="py-2 px-3 text-right">Revenue</th>
                      <th className="py-2 px-3 text-right">Other Inc</th>
                      <th className="py-2 px-3 text-right">Expenses</th>
                      <th className="py-2 px-3 text-right">Op. Profit</th>
                      <th className="py-2 px-3 text-right">EBITDA*</th>
                      <th className="py-2 px-3 text-right">Interest</th>
                      <th className="py-2 px-3 text-right">Dep.</th>
                      <th className="py-2 px-3 text-right">PBT</th>
                      <th className="py-2 px-3 text-right">Tax %</th>
                      <th className="py-2 px-3 text-right">Net Profit</th>
                      <th className="py-2 px-3 text-right">EPS</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {[...pl].reverse().map((r, i) => (
                      <tr key={`${r.year}-${r.period_type}-${i}`} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="py-2 px-3 font-semibold">{r.year} {r.period_type === 'TTM' ? '(TTM)' : ''}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.sales)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.other_income)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.expenses)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.operating_profit)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.ebitda_computed)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.interest)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.depreciation)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.profit_before_tax)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.tax_percentage, '%')}</td>
                        <td className="py-2 px-3 text-right text-emerald-500 font-semibold">{formatNum(r.net_profit)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.eps)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
            )
          )}

          {/* TAB 2: BALANCE SHEET */}
          {tab === 'bs' && (
            bs.length === 0 ? (
              <div className="p-6 rounded border border-slate-200 dark:border-slate-800 text-center text-xs text-slate-400">
                Balance sheet data is not available for {c.company_id} in the current dataset.
              </div>
            ) : (
            <>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={bs}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                    <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                    <Legend />
                    <Bar dataKey="total_assets" name="Total Assets (₹Cr)" fill="#10b981" />
                    <Bar dataKey="borrowings" name="Borrowings (₹Cr)" fill="#ef4444" />
                    <Bar dataKey="reserves" name="Reserves (₹Cr)" fill="#0ea5e9" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                      <th className="py-2 px-3">Year</th>
                      <th className="py-2 px-3 text-right">Share Cap.</th>
                      <th className="py-2 px-3 text-right">Reserves</th>
                      <th className="py-2 px-3 text-right">Borrowings</th>
                      <th className="py-2 px-3 text-right">Other Liab.</th>
                      <th className="py-2 px-3 text-right">Total Liab.</th>
                      <th className="py-2 px-3 text-right">Fixed Assets</th>
                      <th className="py-2 px-3 text-right">CWIP</th>
                      <th className="py-2 px-3 text-right">Investments</th>
                      <th className="py-2 px-3 text-right">Other Assets</th>
                      <th className="py-2 px-3 text-right">Total Assets</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {[...bs].reverse().map(r => (
                      <tr key={r.year} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="py-2 px-3 font-semibold">{r.year}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.equity_capital)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.reserves)}</td>
                        <td className="py-2 px-3 text-right text-rose-400">{formatNum(r.borrowings)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.other_liabilities)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.total_liabilities)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.fixed_assets)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.cwip)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.investments)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.other_asset)}</td>
                        <td className="py-2 px-3 text-right text-emerald-500 font-semibold">{formatNum(r.total_assets)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="text-[11px] text-slate-400">
                Note: Source balance sheet aggregates current assets/cash under "Other Assets" and current liabilities under "Other Liabilities".
              </p>
            </>
            )
          )}

          {/* TAB 3: CASH FLOW */}
          {tab === 'cf' && (
            cf.length === 0 ? (
              <div className="p-6 rounded border border-slate-200 dark:border-slate-800 text-center text-xs text-slate-400">
                Cash flow data is not available for {c.company_id} in the current dataset.
              </div>
            ) : (
            <>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={cf}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                    <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                    <Legend />
                    <Area type="monotone" dataKey="operating_activity" name="Operating CF" stroke="#10b981" fill="#10b981" fillOpacity={0.2} />
                    <Area type="monotone" dataKey="investing_activity" name="Investing CF" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.15} />
                    <Area type="monotone" dataKey="financing_activity" name="Financing CF" stroke="#ef4444" fill="#ef4444" fillOpacity={0.15} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                      <th className="py-2 px-3">Year</th>
                      <th className="py-2 px-3 text-right">Operating CF</th>
                      <th className="py-2 px-3 text-right">Investing CF</th>
                      <th className="py-2 px-3 text-right">Financing CF</th>
                      <th className="py-2 px-3 text-right">Net Cash Flow</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {[...cf].reverse().map(r => (
                      <tr key={r.year} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="py-2 px-3 font-semibold">{r.year}</td>
                        <td className="py-2 px-3 text-right text-emerald-500">{formatNum(r.operating_activity)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.investing_activity)}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.financing_activity)}</td>
                        <td className="py-2 px-3 text-right font-semibold">{formatNum(r.net_cash_flow)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
            )
          )}

          {/* TAB 4: FINANCIAL RATIOS */}
          {tab === 'ratios' && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
              <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-2">
                <h3 className="font-semibold text-emerald-500 uppercase font-mono">Profitability & Quality</h3>
                <div className="flex justify-between"><span>ROE</span><span className="font-mono">{formatNum(latestRatio.return_on_equity_pct, '%')}</span></div>
                <div className="flex justify-between"><span>ROCE</span><span className="font-mono">{formatNum(c.roce_percentage, '%')}</span></div>
                <div className="flex justify-between"><span>ROA (Computed)</span><span className="font-mono">{formatNum(s.roa_pct, '%')}</span></div>
                <div className="flex justify-between"><span>Operating Margin</span><span className="font-mono">{formatNum(latestRatio.operating_profit_margin_pct, '%')}</span></div>
                <div className="flex justify-between"><span>Net Profit Margin</span><span className="font-mono">{formatNum(latestRatio.net_profit_margin_pct, '%')}</span></div>
                <div className="flex justify-between"><span>Composite Quality Score</span><span className="font-mono font-semibold text-emerald-400">{formatNum(latestRatio.composite_quality_score)}</span></div>
              </div>

              <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-2">
                <h3 className="font-semibold text-sky-400 uppercase font-mono">Cash Flow & Efficiency</h3>
                <div className="flex justify-between"><span>Free Cash Flow</span><span className="font-mono">{formatCr(latestRatio.free_cash_flow_cr)}</span></div>
                <div className="flex justify-between"><span>Cash From Operations</span><span className="font-mono">{formatCr(latestRatio.cash_from_operations_cr)}</span></div>
                <div className="flex justify-between"><span>CapEx (Investing Proxy)</span><span className="font-mono">{formatCr(latestRatio.capex_cr)}</span></div>
                <div className="flex justify-between"><span>FCF Conversion</span><span className="font-mono">{formatNum(latestRatio.fcf_conversion_rate_pct, '%')}</span></div>
                <div className="flex justify-between"><span>Asset Turnover</span><span className="font-mono">{formatNum(latestRatio.asset_turnover, 'x')}</span></div>
                <div className="flex justify-between"><span>Dividend Payout Ratio</span><span className="font-mono">{formatNum(latestRatio.dividend_payout_ratio_pct, '%')}</span></div>
              </div>

              <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-2">
                <h3 className="font-semibold text-indigo-400 uppercase font-mono">Growth & Per-Share</h3>
                <div className="flex justify-between"><span>Book Value / Share (Computed)</span><span className="font-mono">{formatINR(latestRatio.book_value_per_share)}</span></div>
                <div className="flex justify-between"><span>Book Value (Header)</span><span className="font-mono">{formatINR(c.book_value)}</span></div>
                <div className="flex justify-between"><span>Revenue CAGR (3Y)</span><span className="font-mono">{formatNum(latestRatio.revenue_cagr_3yr, '%')}</span></div>
                <div className="flex justify-between"><span>Revenue CAGR (5Y)</span><span className="font-mono">{formatNum(latestRatio.revenue_cagr_5yr, '%')}</span></div>
                <div className="flex justify-between"><span>PAT CAGR (5Y)</span><span className="font-mono">{formatNum(latestRatio.pat_cagr_5yr, '%')}</span></div>
                <div className="flex justify-between"><span>EPS CAGR (5Y)</span><span className="font-mono">{formatNum(latestRatio.eps_cagr_5yr, '%')}</span></div>
                <div className="flex justify-between"><span>FCF CAGR (5Y)</span><span className="font-mono">{formatNum(latestRatio.fcf_cagr_5yr, '%')}</span></div>
              </div>

              <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-2">
                <h3 className="font-semibold text-cyan-500 uppercase font-mono">Leverage</h3>
                <div className="flex justify-between"><span>Debt-to-Equity</span><span className="font-mono">{formatNum(latestRatio.debt_to_equity)}</span></div>
                <div className="flex justify-between"><span>D/E YoY Change</span><span className="font-mono">{formatNum(latestRatio.de_yoy_change_pct, '%')}</span></div>
                <div className="flex justify-between"><span>Interest Coverage</span><span className="font-mono">{formatNum(latestRatio.interest_coverage, 'x')}</span></div>
                <div className="flex justify-between"><span>Total Debt</span><span className="font-mono">{formatCr(latestRatio.total_debt_cr)}</span></div>
              </div>

              <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-2">
                <h3 className="font-semibold text-amber-500 uppercase font-mono">Liquidity</h3>
                <div className="flex justify-between"><span>Current Ratio</span><span className="font-mono text-slate-400">Data unavailable</span></div>
                <div className="flex justify-between"><span>Quick Ratio</span><span className="font-mono text-slate-400">Data unavailable</span></div>
                <p className="text-[11px] text-slate-400 pt-2">
                  Current assets & liabilities are not separated in the source balance sheet.
                </p>
              </div>

              <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-2">
                <h3 className="font-semibold text-purple-400 uppercase font-mono">
                  Valuation <span className="text-[10px] font-normal text-amber-400">(sample data)</span>
                </h3>
                <div className="flex justify-between"><span>P/E Ratio</span><span className="font-mono">{formatNum(latestMcap.pe_ratio, 'x')}</span></div>
                <div className="flex justify-between"><span>P/B Ratio</span><span className="font-mono">{formatNum(latestMcap.pb_ratio, 'x')}</span></div>
                <div className="flex justify-between"><span>EV / EBITDA</span><span className="font-mono">{formatNum(latestMcap.ev_ebitda, 'x')}</span></div>
                <div className="flex justify-between"><span>Enterprise Value</span><span className="font-mono">{formatCr(latestMcap.enterprise_value_crore)}</span></div>
                <div className="flex justify-between"><span>EPS</span><span className="font-mono">{formatINR(s.eps)}</span></div>
                <div className="flex justify-between"><span>Dividend Yield</span><span className="font-mono">{formatNum(latestMcap.dividend_yield_pct, '%')}</span></div>
              </div>
            </div>
          )}

          {/* TAB 5: HISTORICAL PERFORMANCE */}
          {tab === 'history' && (
            <div className="space-y-4">
              <div className="rounded bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 px-3 py-2 text-xs text-slate-600 dark:text-slate-400">
                Showing <strong>Annual</strong> historical growth & margin trends. Quarterly statements are unavailable in the current dataset.
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={ratios}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                    <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                    <Legend />
                    <Line type="monotone" dataKey="return_on_equity_pct" name="ROE %" stroke="#10b981" strokeWidth={2} />
                    <Line type="monotone" dataKey="operating_profit_margin_pct" name="OPM %" stroke="#0ea5e9" strokeWidth={2} />
                    <Line type="monotone" dataKey="net_profit_margin_pct" name="NPM %" stroke="#f59e0b" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                      <th className="py-2 px-3">Year</th>
                      <th className="py-2 px-3 text-right">Revenue YoY %</th>
                      <th className="py-2 px-3 text-right">Op. Profit YoY %</th>
                      <th className="py-2 px-3 text-right">Net Profit YoY %</th>
                      <th className="py-2 px-3 text-right">ROA %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {[...annualPl].reverse().map(r => (
                      <tr key={r.year}>
                        <td className="py-2 px-3 font-semibold">{r.year}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.revenue_yoy_pct, '%')}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.op_profit_yoy_pct, '%')}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.net_profit_yoy_pct, '%')}</td>
                        <td className="py-2 px-3 text-right">{formatNum(r.roa_computed_pct, '%')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 6: FINANCIAL HEALTH ANALYSIS */}
          {tab === 'health' && (
            <div className="space-y-5 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-1.5">
                  <div className="font-semibold text-slate-900 dark:text-white">Profitability Analysis</div>
                  <p className="text-slate-600 dark:text-slate-400">{health.profitability}</p>
                </div>
                <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-1.5">
                  <div className="font-semibold text-slate-900 dark:text-white">Liquidity Analysis</div>
                  <p className="text-slate-600 dark:text-slate-400">{health.liquidity}</p>
                </div>
                <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-1.5">
                  <div className="font-semibold text-slate-900 dark:text-white">Debt & Leverage Analysis</div>
                  <p className="text-slate-600 dark:text-slate-400">{health.leverage}</p>
                </div>
                <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-1.5">
                  <div className="font-semibold text-slate-900 dark:text-white">Operational Efficiency & Growth</div>
                  <p className="text-slate-600 dark:text-slate-400">{health.efficiency} {health.growth}</p>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded border border-emerald-500/30 bg-emerald-500/5 space-y-2">
                  <div className="font-semibold text-emerald-500">Financial Strengths (Rule-Based)</div>
                  {(health.strengths || []).length ? (
                    <ul className="list-disc pl-4 space-y-1 text-slate-700 dark:text-slate-300">
                      {health.strengths.map((st: string, i: number) => <li key={i}>{st}</li>)}
                    </ul>
                  ) : (
                    <div className="text-slate-400">No quantitative strength rules triggered.</div>
                  )}
                </div>
                <div className="p-4 rounded border border-rose-500/30 bg-rose-500/5 space-y-2">
                  <div className="font-semibold text-rose-500">Potential Financial Concerns (Rule-Based)</div>
                  {(health.concerns || []).length ? (
                    <ul className="list-disc pl-4 space-y-1 text-slate-700 dark:text-slate-300">
                      {health.concerns.map((cn: string, i: number) => <li key={i}>{cn}</li>)}
                    </ul>
                  ) : (
                    <div className="text-slate-400">No quantitative concern rules triggered.</div>
                  )}
                </div>
              </div>

              {data.stored_prosandcons && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-1.5">
                    <div className="font-semibold text-emerald-500">Stored Pros (Dataset Notes)</div>
                    <p className="text-slate-600 dark:text-slate-400 whitespace-pre-line">
                      {data.stored_prosandcons.pros || 'Not available'}
                    </p>
                  </div>
                  <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-1.5">
                    <div className="font-semibold text-rose-500">Stored Cons (Dataset Notes)</div>
                    <p className="text-slate-600 dark:text-slate-400 whitespace-pre-line">
                      {data.stored_prosandcons.cons || 'Not available'}
                    </p>
                  </div>
                </div>
              )}

              <div className="p-4 rounded border border-slate-200 dark:border-slate-800 space-y-1.5">
                <div className="font-semibold text-slate-900 dark:text-white">Formulas & Assumptions</div>
                <ul className="list-disc pl-4 space-y-1 text-slate-500 dark:text-slate-400">
                  {(health.formulas_assumptions || []).map((f: string, i: number) => <li key={i}>{f}</li>)}
                </ul>
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
};
