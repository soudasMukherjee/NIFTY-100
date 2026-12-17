import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';
import { BasketItem, CompanySummary, HistoryItem, MarketStatus, SavedItem, User } from '../types';

interface AppContextType {
  user: User | null;
  authChecked: boolean;
  setUser: (u: User | null) => void;
  theme: 'dark' | 'light';
  toggleTheme: () => void;
  companies: CompanySummary[];
  market: MarketStatus | null;
  istClock: string;
  history: HistoryItem[];
  basket: BasketItem[];
  saved: SavedItem[];
  toast: string | null;
  showToast: (msg: string) => void;
  refreshUserCollections: () => Promise<void>;
  refreshCompanies: () => Promise<void>;
  addToBasket: (ticker: string) => Promise<void>;
  removeFromBasket: (ticker: string) => Promise<void>;
  recordView: (ticker: string, section?: string) => Promise<void>;
  removeHistory: (ticker: string) => Promise<void>;
  clearHistory: () => Promise<void>;
  toggleSaveStock: (ticker: string, currentlySaved: boolean) => Promise<void>;
  logout: () => Promise<void>;
}

const AppContext = createContext<AppContextType | null>(null);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    const savedTheme = localStorage.getItem('nifty100_theme');
    return savedTheme === 'light' ? 'light' : 'dark';
  });
  const [companies, setCompanies] = useState<CompanySummary[]>([]);
  const [market, setMarket] = useState<MarketStatus | null>(null);
  const [istClock, setIstClock] = useState<string>(() =>
    new Date().toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour12: false }) + ' IST'
  );
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [basket, setBasket] = useState<BasketItem[]>([]);
  const [saved, setSaved] = useState<SavedItem[]>([]);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    localStorage.setItem('nifty100_theme', theme);
  }, [theme]);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    setTimeout(() => {
      setToast(prev => (prev === msg ? null : prev));
    }, 2800);
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme(prev => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const refreshCompanies = useCallback(async () => {
    try {
      const data = await api.getCompanies();
      setCompanies(data.companies || []);
      if (data.market) setMarket(data.market);
    } catch {
      // ignore if not ready
    }
  }, []);

  const refreshUserCollections = useCallback(async () => {
    try {
      const [h, b, s] = await Promise.all([api.getHistory(), api.getBasket(), api.getSaved()]);
      setHistory(h.items || []);
      setBasket(b.items || []);
      setSaved(s.items || []);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    const timer = setInterval(() => {
      setIstClock(new Date().toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour12: false }) + ' IST');
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!user) return;
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${proto}//${window.location.host}/ws/market`);
    ws.onmessage = ev => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.market) setMarket(msg.market);
        if (msg.quotes) {
          setCompanies(prev =>
            prev.map(c => {
              const q = msg.quotes[c.company_id];
              return q
                ? {
                    ...c,
                    price: q.price,
                    prev_close: q.prev_close,
                    change: q.change,
                    change_pct: q.change_pct,
                    day_high: q.day_high,
                    day_low: q.day_low,
                    volume: q.volume,
                    as_of: q.as_of,
                    price_source: q.source,
                    price_is_sample: Boolean(q.is_sample_data ?? q.source !== 'live'),
                    price_label: q.data_label ?? (q.source === 'live' ? 'live' : 'sample data'),
                  }
                : c;
            })
          );
        }
      } catch {
        // ignore
      }
    };
    return () => ws.close();
  }, [user]);

  useEffect(() => {
    (async () => {
      try {
        const me = await api.getMe();
        setUser(me.user);
        await Promise.all([refreshCompanies(), refreshUserCollections()]);
      } catch {
        setUser(null);
      } finally {
        setAuthChecked(true);
      }
    })();
  }, [refreshCompanies, refreshUserCollections]);

  const addToBasket = useCallback(async (ticker: string) => {
    await api.addToBasket(ticker);
    await refreshUserCollections();
    showToast(`${ticker} added to My Stock Basket`);
  }, [refreshUserCollections, showToast]);

  const removeFromBasket = useCallback(async (ticker: string) => {
    await api.removeFromBasket(ticker);
    await refreshUserCollections();
    showToast(`${ticker} removed from My Stock Basket`);
  }, [refreshUserCollections, showToast]);

  const recordView = useCallback(async (ticker: string, section = 'overview') => {
    try {
      await api.recordHistory(ticker, section);
      const h = await api.getHistory();
      setHistory(h.items || []);
    } catch {
      // ignore
    }
  }, []);

  const removeHistory = useCallback(async (ticker: string) => {
    await api.removeHistoryItem(ticker);
    const h = await api.getHistory();
    setHistory(h.items || []);
  }, []);

  const clearHistory = useCallback(async () => {
    await api.clearHistory();
    setHistory([]);
    showToast('Recently viewed history cleared');
  }, [showToast]);

  const toggleSaveStock = useCallback(async (ticker: string, currentlySaved: boolean) => {
    if (currentlySaved) {
      await api.removeSaved(ticker);
      showToast(`${ticker} removed from Saved Stocks`);
    } else {
      await api.saveStock(ticker);
      showToast(`${ticker} saved to My Profile`);
    }
    await refreshUserCollections();
  }, [refreshUserCollections, showToast]);

  const logout = useCallback(async () => {
    await api.logout();
    setUser(null);
  }, []);

  return (
    <AppContext.Provider
      value={{
        user,
        authChecked,
        setUser,
        theme,
        toggleTheme,
        companies,
        market,
        istClock,
        history,
        basket,
        saved,
        toast,
        showToast,
        refreshUserCollections,
        refreshCompanies,
        addToBasket,
        removeFromBasket,
        recordView,
        removeHistory,
        clearHistory,
        toggleSaveStock,
        logout,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp(): AppContextType {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
