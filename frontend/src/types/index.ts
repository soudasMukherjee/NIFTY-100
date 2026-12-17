export interface User {
  id: number;
  email: string;
  full_name: string;
  auth_provider: string;
  avatar_url?: string | null;
  created_at?: string;
  last_login_at?: string;
}

export interface MarketStatus {
  status: 'LIVE' | 'PRE_OPEN' | 'CLOSED';
  label: string;
  ist_time: string;
  is_open: boolean;
  next_open: string;
}

export interface CompanySummary {
  company_id: string;
  company_name: string;
  sector: string;
  sub_sector?: string | null;
  index_weight_pct?: number | null;
  price?: number | null;
  prev_close?: number | null;
  change?: number | null;
  change_pct?: number | null;
  day_high?: number | null;
  day_low?: number | null;
  high_52w?: number | null;
  low_52w?: number | null;
  volume?: number | null;
  as_of?: string | null;
  price_source?: 'live' | 'db';
  price_is_sample?: boolean;
  price_label?: string;
  market_cap_crore?: number | null;
  pe_ratio?: number | null;
  pb_ratio?: number | null;
  roe_pct?: number | null;
  roce_pct?: number | null;
  opm_pct?: number | null;
  de_ratio?: number | null;
  revenue_cagr_5yr?: number | null;
  pat_cagr_5yr?: number | null;
  composite_score?: number | null;
  signal: {
    verdict: string;
    type: 'BUY' | 'HOLD' | 'SELL';
    direction: string;
  };
}

export interface OverviewStats {
  total_companies: number;
  companies_analysed: number;
  reporting_year_min: number | null;
  reporting_year_max: number | null;
  total_sectors: number;
  latest_db_update: string | null;
  last_updated?: string | null;
  data_sources?: {
    fundamentals: string;
    prices_historical: string;
    valuation: string;
  };
  total_financial_rows: number;
  quarterly_supported: boolean;
  market: MarketStatus;
}

export interface IndexQuote {
  id: string;
  name: string;
  symbol: string;
  price: number | null;
  change: number | null;
  change_pct: number | null;
  as_of: string | null;
  status: 'live' | 'delayed' | 'unavailable';
}

export interface HistoryItem {
  company_id: string;
  company_name: string;
  company_logo?: string | null;
  sector?: string | null;
  last_section?: string | null;
  viewed_at: string;
  price?: number | null;
  change_pct?: number | null;
}

export interface BasketItem {
  company_id: string;
  company_name: string;
  company_logo?: string | null;
  broad_sector?: string | null;
  added_at: string;
  price?: number | null;
  change_pct?: number | null;
  pe_ratio?: number | null;
  pb_ratio?: number | null;
  return_on_equity_pct?: number | null;
  roce_percentage?: number | null;
  net_profit_margin_pct?: number | null;
  debt_to_equity?: number | null;
  composite_quality_score?: number | null;
  market_cap_crore?: number | null;
}

export interface SavedItem {
  company_id: string;
  company_name: string;
  company_logo?: string | null;
  broad_sector?: string | null;
  notes?: string;
  saved_at: string;
  price?: number | null;
  change_pct?: number | null;
  pe_ratio?: number | null;
  return_on_equity_pct?: number | null;
  composite_quality_score?: number | null;
}

export interface SectorRow {
  broad_sector: string;
  company_count: number;
  total_weight_pct: number;
  total_mcap_crore: number;
  avg_roe_pct: number | null;
  avg_pe_ratio: number | null;
  avg_quality_score: number | null;
}
