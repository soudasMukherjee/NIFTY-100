import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ArrowRight, Clock, Search, TrendingDown, TrendingUp } from 'lucide-react';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import { IndexQuote, OverviewStats, SectorRow } from '../types';
import { formatINR, formatNum, formatShortTime } from '../utils/format';

export const DashboardPage: React.FC = () => {
  const { companies, history, istClock, market } = useApp();
  const navigate = useNavigate();

  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [indices, setIndices] = useState<IndexQuote[]>([]);
  const [sectors, setSectors] = useState<SectorRow[]>([]);
  const [query, setQuery] = useState('');
  const [showSuggest, setShowSuggest] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 12;

  useEffect(() => {
    api.getOverview().then(setOverview).catch(() => {});
    api.getIndices().then(d => setIndices(d.indices || [])).catch(() => {});
    api.getSectors().then(d => setSectors(d.sectors || [])).catch(() => {});
  }, []);

  const suggestions = query.trim()
    ? companies
        .filter(
          c =>
            c.company_id.toLowerCase().includes(query.toLowerCase()) ||
            c.company_name.toLowerCase().includes(query.toLowerCase())
        )
        .slice(0, 8)
    : [];

  const livePool = companies.filter(c => c.price_source === 'live' && c.change_pct != null);
  const moverPool = livePool.length > 0
    ? livePool
    : companies.filter(c => c.change_pct != null);
  const sortedByChange = [...moverPool].sort((a, b) => (b.change_pct || 0) - (a.change_pct || 0));
  const topGainers = sortedByChange.slice(0, 4);
  const topLosers = [...sortedByChange].reverse().slice(0, 4);
  const marqueeList = [...topGainers, ...topLosers, ...sortedByChange.slice(4, 16)];

  const totalPages = Math.max(1, Math.ceil(companies.length / pageSize));
  const pagedCompanies = companies.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-6">
      {/* Live Moving Ticker Tape: Up vs Down Today */}
      {marqueeList.length > 0 && (
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden py-2.5">
          <div className="animate-marquee flex items-center gap-6 px-4">
            {[...marqueeList, ...marqueeList].map((c, idx) => {
              const pct = c.change_pct || 0;
              const up = pct >= 0;
              return (
                <Link
                  key={`${c.company_id}-${idx}`}
                  to={`/company/${c.company_id}`}
                  className="flex items-center gap-2 whitespace-nowrap text-xs sm:text-sm font-mono hover:opacity-80"
                >
                  <span className={`text-[10px] ${up ? 'text-emerald-500' : 'text-rose-500'}`}>{up ? '▲' : '▼'}</span>
                  <span className="font-bold text-slate-900 dark:text-white">{c.company_id}</span>
                  <span className="text-slate-600 dark:text-slate-300 tabular-nums">{formatINR(c.price)}</span>
                  <span className={`font-semibold tabular-nums ${up ? 'text-emerald-500' : 'text-rose-500'}`}>
                    {up ? '+' : ''}{pct.toFixed(2)}%
                  </span>
                  <span className="text-slate-700">|</span>
                </Link>
              );
            })}
          </div>
        </div>
      )}
      {/* Welcome & Prominent Autocomplete Search */}
      <section className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-6">
        <div className="max-w-3xl space-y-3">
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
            Market Intelligence at Your Fingertips
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Explore company fundamentals, financial statements, valuation metrics and historical performance across the NIFTY 100 universe.
          </p>

          <div className="relative pt-2">
            <div className="flex items-center bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 focus-within:border-emerald-500 rounded-md px-3.5 py-2.5">
              <Search className="w-4 h-4 text-slate-400 mr-2.5 shrink-0" />
              <input
                type="text"
                value={query}
                onFocus={() => setShowSuggest(true)}
                onChange={e => {
                  setQuery(e.target.value);
                  setShowSuggest(true);
                }}
                placeholder="Search company name or ticker symbol..."
                className="w-full bg-transparent text-sm focus:outline-none text-slate-900 dark:text-white placeholder-slate-400"
              />
            </div>

            {showSuggest && suggestions.length > 0 && (
              <div className="absolute left-0 right-0 mt-1 bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-700 rounded-md shadow-xl z-30 max-h-72 overflow-y-auto">
                {suggestions.map(c => (
                  <button
                    key={c.company_id}
                    onClick={() => navigate(`/company/${c.company_id}`)}
                    className="w-full text-left px-4 py-2.5 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center justify-between border-b border-slate-100 dark:border-slate-800 last:border-0"
                  >
                    <div>
                      <span className="font-mono font-semibold text-sm text-slate-900 dark:text-white">{c.company_id}</span>
                      <span className="ml-2 text-xs text-slate-500 dark:text-slate-400">{c.company_name}</span>
                    </div>
                    <span className="text-xs text-slate-400">{c.sector}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Market Indices & Database Coverage */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4">
          <div className="text-xs text-slate-500 dark:text-slate-400">Total Companies Covered</div>
          <div className="text-2xl font-bold font-mono mt-1 tabular-nums">{overview?.total_companies ?? companies.length}</div>
          <div className="text-[11px] text-slate-400 mt-1">NIFTY 100 SQLite Universe</div>
        </div>
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4">
          <div className="text-xs text-slate-500 dark:text-slate-400">Companies Analysed</div>
          <div className="text-2xl font-bold font-mono mt-1 tabular-nums">{overview?.companies_analysed ?? '--'}</div>
          <div className="text-[11px] text-slate-400 mt-1">Annual P&L Statements</div>
        </div>
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4">
          <div className="text-xs text-slate-500 dark:text-slate-400">Reporting Years</div>
          <div className="text-2xl font-bold font-mono mt-1 tabular-nums">
            {overview ? `${overview.reporting_year_min}–${overview.reporting_year_max}` : '--'}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">Annual Fiscal Coverage</div>
        </div>
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4">
          <div className="text-xs text-slate-500 dark:text-slate-400">Total Sectors</div>
          <div className="text-2xl font-bold font-mono mt-1 tabular-nums">{overview?.total_sectors ?? sectors.length}</div>
          <div className="text-[11px] text-slate-400 mt-1">Broad Industry Groups</div>
        </div>
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4">
          <div className="text-xs text-slate-500 dark:text-slate-400">Latest Price / Live IST</div>
          <div className="text-xl font-bold font-mono mt-1 tabular-nums">{overview?.latest_db_update ?? '--'}</div>
          <div className="text-[11px] font-mono text-emerald-500 mt-1 tabular-nums">
            {market?.label || overview?.market?.label || 'NSE'} • {istClock}
          </div>
        </div>
      </section>

      {/* Data Source & Last-Updated Strip */}
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600 dark:text-slate-400">
        <div>
          <span className="font-semibold text-slate-800 dark:text-slate-200">Data Source:</span>{' '}
          {overview?.data_sources?.fundamentals || 'NIFTY-100 Core Excel ETL (nifty100.db)'} • Prices/Valuation:{' '}
          <span className="text-amber-500 font-medium">sample data (stock_prices.xlsx, market_cap.xlsx)</span> & Live Yahoo Finance/NSE
        </div>
        <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
          Last Updated: <span className="text-slate-800 dark:text-slate-200">{overview?.last_updated ?? overview?.latest_db_update ?? '--'}</span>
        </div>
      </div>

      {/* Benchmark Indices + Top Gainers / Losers */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Benchmark Indices</h2>
            <span className="text-[11px] font-mono text-slate-400">Yahoo Finance / NSE</span>
          </div>
          <div className="space-y-2">
            {indices.map(idx => (
              <div key={idx.id} className="flex items-center justify-between py-2 border-b border-slate-100 dark:border-slate-800 last:border-0">
                <div>
                  <div className="text-xs font-semibold">{idx.name}</div>
                  <div className="text-[10px] font-mono text-slate-400 uppercase">{idx.status}{idx.as_of ? ` • ${idx.as_of}` : ''}</div>
                </div>
                {idx.price != null ? (
                  <div className="text-right font-mono">
                    <div className="text-sm font-bold tabular-nums">{idx.price.toLocaleString('en-IN')}</div>
                    <div className={`text-xs tabular-nums ${(idx.change_pct || 0) >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                      {(idx.change_pct || 0) >= 0 ? '+' : ''}{idx.change_pct?.toFixed(2)}%
                    </div>
                  </div>
                ) : (
                  <span className="text-xs text-slate-400 font-mono">Data unavailable</span>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400">
            <TrendingUp className="w-4 h-4" /> Top Performers ({livePool.length > 0 ? 'Live Today' : 'Latest Session'})
          </h2>
          <div className="space-y-2">
            {topGainers.map(c => (
              <Link key={c.company_id} to={`/company/${c.company_id}`} className="flex items-center justify-between py-1.5 hover:bg-slate-50 dark:hover:bg-slate-800/50 px-2 rounded">
                <div>
                  <span className="font-mono text-xs font-semibold">{c.company_id}</span>
                  <span className="ml-2 text-xs text-slate-500 truncate">{c.sector}</span>
                </div>
                <span className="font-mono text-xs text-emerald-500 font-semibold tabular-nums">+{c.change_pct?.toFixed(2)}%</span>
              </Link>
            ))}
          </div>
        </div>

        <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-1.5 text-rose-600 dark:text-rose-400">
            <TrendingDown className="w-4 h-4" /> Bottom Performers ({livePool.length > 0 ? 'Live Today' : 'Latest Session'})
          </h2>
          <div className="space-y-2">
            {topLosers.map(c => (
              <Link key={c.company_id} to={`/company/${c.company_id}`} className="flex items-center justify-between py-1.5 hover:bg-slate-50 dark:hover:bg-slate-800/50 px-2 rounded">
                <div>
                  <span className="font-mono text-xs font-semibold">{c.company_id}</span>
                  <span className="ml-2 text-xs text-slate-500 truncate">{c.sector}</span>
                </div>
                <span className="font-mono text-xs text-rose-500 font-semibold tabular-nums">{c.change_pct?.toFixed(2)}%</span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Recently Viewed Strip */}
      {history.length > 0 && (
        <section className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <Clock className="w-4 h-4 text-emerald-500" /> Recently Viewed Stocks
            </h2>
            <Link to="/history" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline flex items-center gap-1">
              View All History <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2.5">
            {history.slice(0, 6).map(h => (
              <Link
                key={h.company_id}
                to={`/company/${h.company_id}`}
                className="p-3 rounded border border-slate-200 dark:border-slate-800 hover:border-emerald-500/60 transition-colors"
              >
                <div className="font-mono text-xs font-bold">{h.company_id}</div>
                <div className="text-[11px] text-slate-500 truncate">{h.company_name}</div>
                <div className="mt-1.5 font-mono text-xs tabular-nums">
                  {h.price != null ? formatINR(h.price) : 'N/A'}
                </div>
                <div className="text-[10px] text-slate-400 mt-0.5">{formatShortTime(h.viewed_at)}</div>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Sector Distribution Interactive Chart */}
      <section className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-base font-semibold">Sector Distribution (Click a bar to explore)</h2>
            <p className="text-xs text-slate-500">NIFTY 100 index weight (%) by broad sector</p>
          </div>
          <Link to="/sectors" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline">
            Full Sector Analysis →
          </Link>
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={sectors}
              onClick={(state: any) => {
                if (state?.activeLabel) navigate(`/sectors?sector=${encodeURIComponent(state.activeLabel)}`);
              }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
              <XAxis dataKey="broad_sector" tick={{ fontSize: 11, fill: '#94a3b8' }} />
              <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
              <Tooltip
                contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }}
              />
              <Bar dataKey="total_weight_pct" name="Index Weight %" fill="#10b981" radius={[3, 3, 0, 0]} cursor="pointer" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Featured Companies Table */}
      <section className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h2 className="text-base font-semibold">Featured NIFTY 100 Companies</h2>
          <Link to="/stocks" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline">
            Explore All ({companies.length}) →
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#0d121c] text-slate-500 uppercase font-mono">
                <th className="py-2.5 px-4">Company</th>
                <th className="py-2.5 px-3">Ticker</th>
                <th className="py-2.5 px-3">Sector</th>
                <th className="py-2.5 px-3 text-right">Price (DB = sample data)</th>
                <th className="py-2.5 px-3 text-right">OPM %</th>
                <th className="py-2.5 px-3 text-right">ROE %</th>
                <th className="py-2.5 px-4 text-right">Quality</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {pagedCompanies.map(c => (
                <tr key={c.company_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 px-4 font-medium">
                    <Link to={`/company/${c.company_id}`} className="text-emerald-600 dark:text-emerald-400 hover:underline">
                      {c.company_name}
                    </Link>
                  </td>
                  <td className="py-2.5 px-3 font-mono font-semibold">{c.company_id}</td>
                  <td className="py-2.5 px-3 text-slate-500 dark:text-slate-400">{c.sector}</td>
                  <td className="py-2.5 px-3 text-right font-mono tabular-nums">{formatINR(c.price)}</td>
                  <td className="py-2.5 px-3 text-right font-mono tabular-nums">{formatNum(c.opm_pct, '%')}</td>
                  <td className="py-2.5 px-3 text-right font-mono tabular-nums">{formatNum(c.roe_pct, '%')}</td>
                  <td className="py-2.5 px-4 text-right font-mono font-semibold tabular-nums">
                    {formatNum(c.composite_score)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="p-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
          <span className="text-slate-500">Page {page} of {totalPages}</span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage(p => Math.max(1, p - 1))}
              className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
            >
              Prev
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage(p => Math.min(totalPages, p + 1))}
              className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </section>
    </div>
  );
};
