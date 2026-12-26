import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ArrowDownRight, ArrowUpRight, Radio, RefreshCw, Search } from 'lucide-react';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import { formatINR } from '../utils/format';

function getSessionProgressPct(): { pct: number; elapsedLabel: string; remainingLabel: string } {
  const now = new Date();
  const istParts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
    .formatToParts(now)
    .reduce<Record<string, number>>((acc, p) => {
      if (p.type === 'hour' || p.type === 'minute') acc[p.type] = Number(p.value);
      return acc;
    }, {});

  const mins = (istParts.hour || 0) * 60 + (istParts.minute || 0);
  const openMins = 9 * 60 + 15; // 09:15 IST
  const closeMins = 15 * 60 + 30; // 15:30 IST
  const total = closeMins - openMins; // 375 mins

  if (mins < openMins) {
    return { pct: 0, elapsedLabel: 'Pre-market', remainingLabel: `${openMins - mins}m to open` };
  }
  if (mins >= closeMins) {
    return { pct: 100, elapsedLabel: '375m / 375m', remainingLabel: 'Session Closed' };
  }
  const elapsed = mins - openMins;
  const pct = Math.min(100, Math.max(0, Math.round((elapsed / total) * 100)));
  return {
    pct,
    elapsedLabel: `${elapsed}m elapsed`,
    remainingLabel: `${closeMins - mins}m left`,
  };
}

export const LiveMarketPage: React.FC = () => {
  const { companies, market, istClock, refreshCompanies, showToast } = useApp();
  const [filter, setFilter] = useState<'ALL' | 'GAINERS' | 'LOSERS'>('ALL');
  const [query, setQuery] = useState('');
  const [sortBy, setSortBy] = useState<'change_desc' | 'change_asc' | 'volume' | 'price'>('change_desc');
  const [syncing, setSyncing] = useState(false);

  const session = getSessionProgressPct();
  const isLive = Boolean(market?.is_open);

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await api.refreshMarket();
      await refreshCompanies();
      showToast(`Live feed synced (${res.live_count} quotes)`);
    } finally {
      setSyncing(false);
    }
  };

  const gainersCount = companies.filter(c => (c.change_pct || 0) > 0).length;
  const losersCount = companies.filter(c => (c.change_pct || 0) < 0).length;
  const unchangedCount = companies.length - gainersCount - losersCount;
  const advPct = companies.length ? Math.round((gainersCount / companies.length) * 100) : 50;

  const rows = useMemo(() => {
    return companies
      .filter(c => {
        if (filter === 'GAINERS' && (c.change_pct || 0) <= 0) return false;
        if (filter === 'LOSERS' && (c.change_pct || 0) >= 0) return false;
        if (
          query.trim() &&
          !c.company_id.toLowerCase().includes(query.toLowerCase()) &&
          !c.company_name.toLowerCase().includes(query.toLowerCase())
        ) {
          return false;
        }
        return true;
      })
      .sort((a, b) => {
        if (sortBy === 'change_desc') return (b.change_pct ?? -999) - (a.change_pct ?? -999);
        if (sortBy === 'change_asc') return (a.change_pct ?? 999) - (b.change_pct ?? 999);
        if (sortBy === 'volume') return (b.volume ?? 0) - (a.volume ?? 0);
        return (b.price ?? 0) - (a.price ?? 0);
      });
  }, [companies, filter, query, sortBy]);

  const marqueeItems = companies.slice(0, 25);

  return (
    <div className="space-y-5">
      {/* Moving Live Ticker Marquee */}
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden py-2.5">
        <div className="animate-marquee flex items-center gap-6 px-4">
          {[...marqueeItems, ...marqueeItems].map((c, idx) => {
            const pct = c.change_pct || 0;
            const pos = pct >= 0;
            return (
              <Link
                key={`${c.company_id}-${idx}`}
                to={`/company/${c.company_id}`}
                className="flex items-center gap-2.5 whitespace-nowrap text-sm font-mono hover:opacity-80"
              >
                <span className="font-bold text-slate-900 dark:text-white">{c.company_id}</span>
                <span className="text-slate-600 dark:text-slate-300 tabular-nums">{formatINR(c.price)}</span>
                <span className={`font-semibold tabular-nums ${pos ? 'text-emerald-500' : 'text-rose-500'}`}>
                  {pos ? '+' : ''}{pct.toFixed(2)}%
                </span>
                <span className="text-slate-700">|</span>
              </Link>
            );
          })}
        </div>
      </div>

      {/* Live / Closed Day's Progress Banner */}
      <section className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2.5">
              <span className={`w-3 h-3 rounded-full ${isLive ? 'bg-emerald-500 animate-ping' : 'bg-amber-500'}`} />
              <h1 className="text-2xl font-bold tracking-tight">
                {isLive ? 'Live Market Feed — NSE Session Active' : "Market Closed — Day's Session Progress"}
              </h1>
            </div>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              {isLive
                ? `Auto-updating live quotes • IST: ${istClock}`
                : `Showing final session progress & closing prices • Next open: ${market?.next_open || '--'} • IST: ${istClock}`}
            </p>
          </div>

          <button
            onClick={handleSync}
            disabled={syncing}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-md bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Syncing...' : 'Sync Live Quotes'}
          </button>
        </div>

        {/* Session Progress + Market Breadth Bars */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2">
          <div className="p-4 rounded-md bg-slate-50 dark:bg-[#0b0f17] border border-slate-200 dark:border-slate-800 space-y-2">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="flex items-center gap-1.5 font-semibold">
                <Radio className="w-3.5 h-3.5 text-emerald-500" />
                Trading Day Progress (09:15 – 15:30 IST)
              </span>
              <span className="text-slate-400">{session.elapsedLabel} • {session.remainingLabel}</span>
            </div>
            <div className="w-full h-2.5 bg-slate-200 dark:bg-slate-800 rounded-full overflow-hidden">
              <div
                className="h-full bg-emerald-500 transition-all duration-700"
                style={{ width: `${session.pct}%` }}
              />
            </div>
          </div>

          <div className="p-4 rounded-md bg-slate-50 dark:bg-[#0b0f17] border border-slate-200 dark:border-slate-800 space-y-2">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="flex items-center gap-1.5 font-semibold">
                <Activity className="w-3.5 h-3.5 text-cyan-500" />
                Market Breadth ({companies.length} Stocks)
              </span>
              <span>
                <span className="text-emerald-500 font-semibold">{gainersCount} Adv</span> /{' '}
                <span className="text-rose-500 font-semibold">{losersCount} Dec</span> /{' '}
                <span className="text-slate-400">{unchangedCount} Unch</span>
              </span>
            </div>
            <div className="w-full h-2.5 bg-rose-500/80 rounded-full overflow-hidden flex">
              <div className="h-full bg-emerald-500 transition-all duration-500" style={{ width: `${advPct}%` }} />
            </div>
          </div>
        </div>
      </section>

      {/* Controls */}
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          {(['ALL', 'GAINERS', 'LOSERS'] as const).map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3.5 py-2 rounded-md text-xs font-semibold transition ${
                filter === f
                  ? 'bg-emerald-600 text-white'
                  : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
              }`}
            >
              {f === 'ALL' ? `All (${companies.length})` : f === 'GAINERS' ? `Gainers (${gainersCount})` : `Losers (${losersCount})`}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded-md px-3 py-2">
            <Search className="w-4 h-4 text-slate-400 mr-2" />
            <input
              type="text"
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="Filter ticker or company..."
              className="bg-transparent text-sm focus:outline-none w-48"
            />
          </div>
          <select
            value={sortBy}
            onChange={e => setSortBy(e.target.value as any)}
            className="bg-slate-50 dark:bg-[#0b0f17] border border-slate-300 dark:border-slate-700 rounded-md px-3 py-2 text-sm"
          >
            <option value="change_desc">Top Gainers First</option>
            <option value="change_asc">Top Losers First</option>
            <option value="volume">Highest Volume</option>
            <option value="price">Highest Price</option>
          </select>
        </div>
      </div>

      {/* Large Row Format Stock List */}
      <div className="space-y-2.5">
        {rows.map(c => {
          const pct = c.change_pct || 0;
          const chg = c.change || 0;
          const isPos = pct >= 0;
          const low = c.day_low ?? c.price ?? 0;
          const high = c.day_high ?? c.price ?? 0;
          const posPct = high > low && c.price != null ? Math.min(100, Math.max(0, ((c.price - low) / (high - low)) * 100)) : 50;

          return (
            <Link
              key={c.company_id}
              to={`/company/${c.company_id}`}
              className="block bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 hover:border-emerald-500/60 rounded-lg px-5 py-4 transition-all"
            >
              <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-center">
                {/* Identity */}
                <div className="md:col-span-4">
                  <div className="flex items-center gap-2.5">
                    <span className="text-lg font-bold font-mono text-slate-900 dark:text-white">{c.company_id}</span>
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-300">
                      {c.sector}
                    </span>
                    <span className="text-[11px] font-mono text-slate-400 uppercase">
                      {c.price_source === 'live' ? 'live' : 'sample data'}
                    </span>
                  </div>
                  <div className="text-sm text-slate-500 dark:text-slate-400 truncate mt-0.5">{c.company_name}</div>
                </div>

                {/* Day Range Bar */}
                <div className="md:col-span-3 space-y-1">
                  <div className="flex justify-between text-xs font-mono text-slate-400 tabular-nums">
                    <span>L: {formatINR(c.day_low)}</span>
                    <span>H: {formatINR(c.day_high)}</span>
                  </div>
                  <div className="w-full h-2 bg-slate-200 dark:bg-slate-800 rounded-full relative overflow-hidden">
                    <div
                      className={`h-full rounded-full ${isPos ? 'bg-emerald-500' : 'bg-rose-500'}`}
                      style={{ width: `${posPct}%` }}
                    />
                  </div>
                </div>

                {/* Volume */}
                <div className="md:col-span-2 text-left md:text-right font-mono">
                  <div className="text-[11px] text-slate-400 uppercase">Volume</div>
                  <div className="text-sm font-semibold tabular-nums">
                    {c.volume != null ? c.volume.toLocaleString('en-IN') : '--'}
                  </div>
                </div>

                {/* Price & Change */}
                <div className="md:col-span-3 flex items-center justify-between md:justify-end gap-4 font-mono">
                  <div className="text-right">
                    <div className="text-xl font-bold text-slate-900 dark:text-white tabular-nums">
                      {formatINR(c.price)}
                    </div>
                    <div className="text-xs text-slate-400 tabular-nums">
                      Prev: {formatINR(c.prev_close)}
                    </div>
                  </div>
                  <div
                    className={`inline-flex items-center gap-1 px-3 py-2 rounded-md text-sm font-bold tabular-nums min-w-[115px] justify-center ${
                      isPos
                        ? 'bg-emerald-500/15 text-emerald-500 border border-emerald-500/30'
                        : 'bg-rose-500/15 text-rose-500 border border-rose-500/30'
                    }`}
                  >
                    {isPos ? <ArrowUpRight className="w-4 h-4" /> : <ArrowDownRight className="w-4 h-4" />}
                    <span>
                      {isPos ? '+' : ''}{pct.toFixed(2)}%
                    </span>
                  </div>
                </div>
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
};
