import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api/client';
import { useApp } from '../context/AppContext';
import { SectorRow } from '../types';
import { formatCr, formatINR, formatNum } from '../utils/format';

export const SectorsPage: React.FC = () => {
  const { companies } = useApp();
  const [searchParams] = useSearchParams();
  const [sectors, setSectors] = useState<SectorRow[]>([]);
  const [selectedSector, setSelectedSector] = useState<string>(searchParams.get('sector') || 'ALL');

  useEffect(() => {
    api.getSectors().then(d => setSectors(d.sectors || [])).catch(() => {});
  }, []);

  const constituents = selectedSector === 'ALL'
    ? companies
    : companies.filter(c => c.sector === selectedSector);

  return (
    <div className="space-y-5">
      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">Sector Analysis</h1>
            <p className="text-xs text-slate-500">Click any sector row or chart bar to explore constituent companies</p>
          </div>
          {selectedSector !== 'ALL' && (
            <button onClick={() => setSelectedSector('ALL')} className="text-xs px-3 py-1 rounded border border-slate-300 dark:border-slate-700">
              Show All Sectors
            </button>
          )}
        </div>

        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={sectors}
              onClick={(st: any) => {
                if (st?.activeLabel) setSelectedSector(st.activeLabel);
              }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
              <XAxis dataKey="broad_sector" tick={{ fontSize: 11, fill: '#94a3b8' }} />
              <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
              <Bar dataKey="total_weight_pct" name="Index Weight %" fill="#10b981" cursor="pointer" />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs font-mono text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                <th className="py-2 px-3">Sector</th>
                <th className="py-2 px-3 text-right">Companies</th>
                <th className="py-2 px-3 text-right">Index Weight %</th>
                <th className="py-2 px-3 text-right">Total MCap (sample data)</th>
                <th className="py-2 px-3 text-right">Avg ROE %</th>
                <th className="py-2 px-3 text-right">Avg P/E (sample data)</th>
                <th className="py-2 px-3 text-right">Avg Quality</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {sectors.map(s => (
                <tr
                  key={s.broad_sector}
                  onClick={() => setSelectedSector(s.broad_sector)}
                  className={`cursor-pointer ${selectedSector === s.broad_sector ? 'bg-emerald-500/10' : 'hover:bg-slate-50 dark:hover:bg-slate-800/40'}`}
                >
                  <td className="py-2 px-3 font-sans font-semibold">{s.broad_sector}</td>
                  <td className="py-2 px-3 text-right">{s.company_count}</td>
                  <td className="py-2 px-3 text-right text-emerald-500">{formatNum(s.total_weight_pct, '%')}</td>
                  <td className="py-2 px-3 text-right">{formatCr(s.total_mcap_crore)}</td>
                  <td className="py-2 px-3 text-right">{formatNum(s.avg_roe_pct, '%')}</td>
                  <td className="py-2 px-3 text-right">{formatNum(s.avg_pe_ratio, 'x')}</td>
                  <td className="py-2 px-3 text-right font-bold">{formatNum(s.avg_quality_score)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-800 rounded-lg p-5">
        <h2 className="text-sm font-semibold mb-3">
          Constituents: {selectedSector} ({constituents.length})
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {constituents.map(c => (
            <Link
              key={c.company_id}
              to={`/company/${c.company_id}`}
              className="p-3 rounded border border-slate-200 dark:border-slate-800 hover:border-emerald-500/50"
            >
              <div className="flex justify-between items-center">
                <span className="font-mono text-xs font-bold">{c.company_id}</span>
                <span className="font-mono text-xs">{formatINR(c.price)}</span>
              </div>
              <div className="text-xs text-slate-500 truncate mt-0.5">{c.company_name}</div>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
};
