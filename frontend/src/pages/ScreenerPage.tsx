import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookmarkPlus, Download, RotateCcw, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import { formatCr, formatNum } from '../utils/format';

export const ScreenerPage: React.FC = () => {
  const { companies, showToast } = useApp();

  const [sector, setSector] = useState('ALL');
  const [minRoe, setMinRoe] = useState('');
  const [minRoce, setMinRoce] = useState('');
  const [maxDe, setMaxDe] = useState('');
  const [maxPe, setMaxPe] = useState('');
  const [minOpm, setMinOpm] = useState('');
  const [minRevGrowth, setMinRevGrowth] = useState('');
  const [minPatGrowth, setMinPatGrowth] = useState('');
  const [minMcap, setMinMcap] = useState('');
  const [sortBy, setSortBy] = useState<'composite_score' | 'roe_pct' | 'pe_ratio' | 'market_cap_crore'>('composite_score');
  const [savedScreens, setSavedScreens] = useState<any[]>([]);
  const [screenName, setScreenName] = useState('');

  const loadSavedScreens = () => {
    api.getScreens().then(d => setSavedScreens(d.items || [])).catch(() => {});
  };

  useEffect(() => {
    loadSavedScreens();
  }, []);

  const sectors = Array.from(new Set(companies.map(c => c.sector).filter(Boolean))).sort();

  const filtered = companies
    .filter(c => {
      if (sector !== 'ALL' && c.sector !== sector) return false;
      if (minRoe !== '' && (c.roe_pct == null || c.roe_pct < Number(minRoe))) return false;
      if (minRoce !== '' && (c.roce_pct == null || c.roce_pct < Number(minRoce))) return false;
      if (maxDe !== '' && (c.de_ratio == null || c.de_ratio > Number(maxDe))) return false;
      if (maxPe !== '' && (c.pe_ratio == null || c.pe_ratio > Number(maxPe))) return false;
      if (minOpm !== '' && (c.opm_pct == null || c.opm_pct < Number(minOpm))) return false;
      if (minRevGrowth !== '' && (c.revenue_cagr_5yr == null || c.revenue_cagr_5yr < Number(minRevGrowth))) return false;
      if (minPatGrowth !== '' && (c.pat_cagr_5yr == null || c.pat_cagr_5yr < Number(minPatGrowth))) return false;
      if (minMcap !== '' && (c.market_cap_crore == null || c.market_cap_crore < Number(minMcap))) return false;
      return true;
    })
    .sort((a, b) => {
      const av = (a as any)[sortBy] ?? -999999;
      const bv = (b as any)[sortBy] ?? -999999;
      return sortBy === 'pe_ratio' ? av - bv : bv - av;
    });

  const resetFilters = () => {
    setSector('ALL');
    setMinRoe('');
    setMinRoce('');
    setMaxDe('');
    setMaxPe('');
    setMinOpm('');
    setMinRevGrowth('');
    setMinPatGrowth('');
    setMinMcap('');
  };

  const handleSaveScreen = async () => {
    if (!screenName.trim()) return;
    await api.saveScreen(screenName, {
      sector, minRoe, minRoce, maxDe, maxPe, minOpm, minRevGrowth, minPatGrowth, minMcap, sortBy,
    });
    setScreenName('');
    loadSavedScreens();
    showToast('Screener filter saved');
  };

  const applySavedScreen = (f: Record<string, any>) => {
    setSector(f.sector ?? 'ALL');
    setMinRoe(f.minRoe ?? '');
    setMinRoce(f.minRoce ?? '');
    setMaxDe(f.maxDe ?? '');
    setMaxPe(f.maxPe ?? '');
    setMinOpm(f.minOpm ?? '');
    setMinRevGrowth(f.minRevGrowth ?? '');
    setMinPatGrowth(f.minPatGrowth ?? '');
    setMinMcap(f.minMcap ?? '');
    if (f.sortBy) setSortBy(f.sortBy);
  };

  const exportCsv = () => {
    const header = 'Ticker,Company,Sector,ROE%,ROCE%,P/E,D/E,OPM%,5YRevCAGR%,MCapCr,QualityScore\n';
    const body = filtered
      .map(c =>
        [
          c.company_id,
          `"${c.company_name}"`,
          `"${c.sector}"`,
          c.roe_pct ?? '',
          c.roce_pct ?? '',
          c.pe_ratio ?? '',
          c.de_ratio ?? '',
          c.opm_pct ?? '',
          c.revenue_cagr_5yr ?? '',
          c.market_cap_crore ?? '',
          c.composite_score ?? '',
        ].join(',')
      )
      .join('\n');
    const blob = new Blob([header + body], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'nifty100_screener.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">Stock Screener</h1>
            <p className="text-xs text-slate-500">Filter NIFTY 100 companies by profitability, valuation, leverage & growth</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button onClick={resetFilters} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-slate-300 dark:border-slate-700 text-xs">
              <RotateCcw className="w-3.5 h-3.5" /> Reset
            </button>
            <button onClick={exportCsv} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-emerald-600 text-white text-xs font-semibold">
              <Download className="w-3.5 h-3.5" /> Export CSV ({filtered.length})
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 text-xs">
          <div>
            <label className="block text-slate-500 mb-1">Sector</label>
            <select value={sector} onChange={e => setSector(e.target.value)} className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5">
              <option value="ALL">All Sectors</option>
              {sectors.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Min ROE (%)</label>
            <input type="number" value={minRoe} onChange={e => setMinRoe(e.target.value)} placeholder="e.g. 15" className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Min ROCE (%)</label>
            <input type="number" value={minRoce} onChange={e => setMinRoce(e.target.value)} placeholder="e.g. 15" className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Max D/E</label>
            <input type="number" step="0.1" value={maxDe} onChange={e => setMaxDe(e.target.value)} placeholder="e.g. 1.0" className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Max P/E</label>
            <input type="number" value={maxPe} onChange={e => setMaxPe(e.target.value)} placeholder="e.g. 30" className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Min OPM (%)</label>
            <input type="number" value={minOpm} onChange={e => setMinOpm(e.target.value)} placeholder="e.g. 15" className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Min 5Y Rev CAGR (%)</label>
            <input type="number" value={minRevGrowth} onChange={e => setMinRevGrowth(e.target.value)} placeholder="e.g. 10" className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Min 5Y PAT CAGR (%)</label>
            <input type="number" value={minPatGrowth} onChange={e => setMinPatGrowth(e.target.value)} placeholder="e.g. 12" className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Min MCap (₹Cr)</label>
            <input type="number" value={minMcap} onChange={e => setMinMcap(e.target.value)} placeholder="e.g. 50000" className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5" />
          </div>
          <div>
            <label className="block text-slate-500 mb-1">Sort By</label>
            <select value={sortBy} onChange={e => setSortBy(e.target.value as any)} className="w-full bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5">
              <option value="composite_score">Quality Score</option>
              <option value="roe_pct">ROE %</option>
              <option value="pe_ratio">P/E (Lowest first)</option>
              <option value="market_cap_crore">Market Cap</option>
            </select>
          </div>
        </div>

        {/* Save Screen */}
        <div className="pt-2 border-t border-slate-200 dark:border-slate-800 flex flex-wrap items-center gap-2 text-xs">
          <input
            type="text"
            value={screenName}
            onChange={e => setScreenName(e.target.value)}
            placeholder="Name this filter set..."
            className="bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded px-2.5 py-1.5"
          />
          <button onClick={handleSaveScreen} className="inline-flex items-center gap-1 px-3 py-1.5 rounded border border-emerald-500/40 text-emerald-500">
            <BookmarkPlus className="w-3.5 h-3.5" /> Save Filter
          </button>
          {savedScreens.map(sc => (
            <div key={sc.id} className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-100 dark:bg-slate-800">
              <button onClick={() => applySavedScreen(sc.filters)} className="hover:underline font-medium">
                {sc.name}
              </button>
              <button onClick={() => api.deleteScreen(sc.id).then(loadSavedScreens)} className="text-slate-400 hover:text-rose-500">
                <Trash2 className="w-3 h-3" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Results Table */}
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg overflow-x-auto">
        <table className="w-full text-xs font-mono text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#0d121c] text-slate-500">
              <th className="py-2.5 px-4">Company</th>
              <th className="py-2.5 px-3">Sector</th>
              <th className="py-2.5 px-3 text-right">MCap (sample data)</th>
              <th className="py-2.5 px-3 text-right">P/E (sample data)</th>
              <th className="py-2.5 px-3 text-right">ROE %</th>
              <th className="py-2.5 px-3 text-right">ROCE %</th>
              <th className="py-2.5 px-3 text-right">D/E</th>
              <th className="py-2.5 px-3 text-right">OPM %</th>
              <th className="py-2.5 px-4 text-right">Quality</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {filtered.map(c => (
              <tr key={c.company_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="py-2.5 px-4 font-sans">
                  <Link to={`/company/${c.company_id}`} className="font-semibold text-emerald-600 dark:text-emerald-400 hover:underline">
                    {c.company_id}
                  </Link>
                  <span className="ml-2 text-slate-500 text-[11px]">{c.company_name}</span>
                </td>
                <td className="py-2.5 px-3 font-sans text-slate-500">{c.sector}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatCr(c.market_cap_crore)}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatNum(c.pe_ratio, 'x')}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatNum(c.roe_pct, '%')}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatNum(c.roce_pct, '%')}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatNum(c.de_ratio)}</td>
                <td className="py-2.5 px-3 text-right tabular-nums">{formatNum(c.opm_pct, '%')}</td>
                <td className="py-2.5 px-4 text-right font-bold text-emerald-500 tabular-nums">{formatNum(c.composite_score)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
