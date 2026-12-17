import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bookmark,
  ChevronDown,
  Clock,
  GitCompare,
  HelpCircle,
  History,
  Info,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PieChart,
  Search,
  Settings,
  ShoppingCart,
  SlidersHorizontal,
  Sun,
  Trash2,
  User as UserIcon,
  X,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { formatINR, formatShortTime } from '../utils/format';

export const Navbar: React.FC = () => {
  const {
    user,
    theme,
    toggleTheme,
    companies,
    market,
    istClock,
    history,
    basket,
    saved,
    removeHistory,
    clearHistory,
    logout,
  } = useApp();

  const navigate = useNavigate();
  const location = useLocation();

  const [searchQuery, setSearchQuery] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  const searchRef = useRef<HTMLDivElement>(null);
  const profileRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      const target = e.target as Node;
      if (searchRef.current && !searchRef.current.contains(target)) setSearchOpen(false);
      if (profileRef.current && !profileRef.current.contains(target)) setProfileOpen(false);
      if (menuRef.current && !menuRef.current.contains(target)) setMenuOpen(false);
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  const matches = searchQuery.trim()
    ? companies
        .filter(
          c =>
            c.company_id.toLowerCase().includes(searchQuery.toLowerCase()) ||
            c.company_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
            (c.sector || '').toLowerCase().includes(searchQuery.toLowerCase())
        )
        .slice(0, 10)
    : companies.slice(0, 8);

  const navLinks = [
    { label: 'Dashboard', to: '/' },
    { label: 'Live Market', to: '/live' },
    { label: 'Market Overview', to: '/market' },
    { label: 'Stock Screener', to: '/screener' },
    { label: 'Compare Stocks', to: '/compare' },
    { label: 'Sector Analysis', to: '/sectors' },
  ];

  const hamburgerItems = [
    { label: 'Dashboard', to: '/', icon: LayoutDashboard },
    { label: 'Live Market', to: '/live', icon: Activity },
    { label: 'My Profile', to: '/profile', icon: UserIcon },
    { label: 'Recently Viewed', to: '/history', icon: History },
    { label: 'My Stock Basket', to: '/basket', icon: ShoppingCart },
    { label: 'Saved Stocks', to: '/saved', icon: Bookmark },
    { label: 'Stock Screener', to: '/screener', icon: SlidersHorizontal },
    { label: 'Compare Stocks', to: '/compare', icon: GitCompare },
    { label: 'Financial Statements', to: '/stocks', icon: BarChart3 },
    { label: 'Sector Analysis', to: '/sectors', icon: PieChart },
    { label: 'Market Overview', to: '/market', icon: Activity },
    { label: 'Settings', to: '/settings', icon: Settings },
    { label: 'Help and Support', to: '/help', icon: HelpCircle },
    { label: 'About the Platform', to: '/about', icon: Info },
  ];

  const handleLogout = async () => {
    setProfileOpen(false);
    setMenuOpen(false);
    await logout();
    navigate('/login');
  };

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 dark:border-slate-800 bg-white/95 dark:bg-[#0d121c]/95 backdrop-blur">
      <div className="max-w-[1800px] mx-auto px-4 sm:px-6 h-20 flex items-center justify-between gap-4">
        {/* Left: Brand */}
        <Link to="/" className="flex items-center gap-3 shrink-0">
          <div className="w-10 h-10 rounded-lg bg-emerald-600 flex items-center justify-center text-white font-bold text-base">
            N1
          </div>
          <div className="leading-tight whitespace-nowrap">
            <div className="font-bold text-base sm:text-lg tracking-tight text-slate-900 dark:text-white">
              NIFTY 100
            </div>
            <div className="text-xs text-slate-500 dark:text-slate-400">
              Financial Intelligence
            </div>
          </div>
        </Link>

        {/* Center: Primary Nav */}
        <nav className="hidden lg:flex items-center gap-1.5 shrink-0">
          {navLinks.map(item => {
            const active = location.pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                className={`px-3.5 py-2 rounded-md text-sm font-medium whitespace-nowrap transition-colors ${
                  active
                    ? 'bg-slate-900 text-white dark:bg-slate-800 dark:text-emerald-400'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800/60'
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        {/* Right: Search, Theme, Basket, Profile, Hamburger */}
        <div className="flex items-center gap-2.5 shrink-0">
          {/* Global Search */}
          <div ref={searchRef} className="relative hidden sm:block">
            <div className="flex items-center bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-md px-3 py-2 w-48 xl:w-64">
              <Search className="w-4 h-4 text-slate-400 mr-2 shrink-0" />
              <input
                type="text"
                value={searchQuery}
                onFocus={() => setSearchOpen(true)}
                onChange={e => {
                  setSearchQuery(e.target.value);
                  setSearchOpen(true);
                }}
                placeholder="Search company or ticker..."
                className="bg-transparent text-sm w-full focus:outline-none text-slate-900 dark:text-slate-100 placeholder-slate-400"
              />
              {searchQuery && (
                <button onClick={() => setSearchQuery('')} className="text-slate-400 hover:text-slate-200">
                  <X className="w-3 h-3" />
                </button>
              )}
            </div>

            {searchOpen && (
              <div className="absolute right-0 mt-1.5 w-80 max-h-96 overflow-y-auto bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-700 rounded shadow-xl z-50">
                {matches.length === 0 ? (
                  <div className="p-3 text-xs text-slate-500">No matching companies found.</div>
                ) : (
                  matches.map(c => (
                    <button
                      key={c.company_id}
                      onClick={() => {
                        setSearchOpen(false);
                        setSearchQuery('');
                        navigate(`/company/${c.company_id}`);
                      }}
                      className="w-full text-left px-3 py-2 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center justify-between border-b border-slate-100 dark:border-slate-800 last:border-0"
                    >
                      <div>
                        <div className="text-xs font-semibold font-mono text-slate-900 dark:text-white">
                          {c.company_id}
                        </div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate max-w-[170px]">
                          {c.company_name}
                        </div>
                      </div>
                      <div className="text-right font-mono">
                        <div className="text-xs text-slate-700 dark:text-slate-200 tabular-nums">
                          {c.price != null ? formatINR(c.price) : 'N/A'}
                        </div>
                        {c.change_pct != null && (
                          <div
                            className={`text-[10px] tabular-nums ${
                              c.change_pct >= 0 ? 'text-emerald-500' : 'text-rose-500'
                            }`}
                          >
                            {c.change_pct >= 0 ? '+' : ''}
                            {c.change_pct.toFixed(2)}%
                          </div>
                        )}
                      </div>
                    </button>
                  ))
                )}
              </div>
            )}
          </div>

          {/* Live IST Clock & Market Status */}
          <div className="hidden 2xl:flex items-center gap-2 px-3 py-2 rounded-md border border-slate-200 dark:border-slate-700 text-xs font-mono whitespace-nowrap shrink-0">
            <span className={`w-2 h-2 rounded-full shrink-0 ${market?.is_open ? 'bg-emerald-500 animate-pulse' : 'bg-slate-400'}`} />
            <span className="text-slate-600 dark:text-slate-300">{market?.label || 'NSE'}</span>
            <span className="text-slate-500 tabular-nums">{istClock}</span>
          </div>

          {/* Theme Toggle */}
          <button
            onClick={toggleTheme}
            title="Toggle Dark/Light Theme"
            className="p-2 rounded border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>

          {/* My Stock Basket (Cart) */}
          <Link
            to="/basket"
            title="My Stock Basket"
            className="relative p-2 rounded border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <ShoppingCart className="w-4 h-4" />
            {basket.length > 0 && (
              <span className="absolute -top-1.5 -right-1.5 min-w-[18px] h-[18px] px-1 rounded-full bg-emerald-600 text-white text-[10px] font-bold flex items-center justify-center">
                {basket.length}
              </span>
            )}
          </Link>

          {/* User Profile Dropdown */}
          <div ref={profileRef} className="relative">
            <button
              onClick={() => {
                setProfileOpen(!profileOpen);
                setMenuOpen(false);
              }}
              className="flex items-center gap-2 pl-1.5 pr-2 py-1 rounded border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              {user?.avatar_url ? (
                <img src={user.avatar_url} alt={user.full_name} className="w-6 h-6 rounded-full object-cover" />
              ) : (
                <div className="w-6 h-6 rounded-full bg-emerald-600 text-white text-xs font-bold flex items-center justify-center">
                  {(user?.full_name || user?.email || 'U')[0].toUpperCase()}
                </div>
              )}
              <span className="hidden md:inline text-sm font-medium max-w-[150px] truncate text-slate-800 dark:text-slate-200">
                {user?.full_name || 'Account'}
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
            </button>

            {profileOpen && (
              <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-700 rounded shadow-2xl z-50 overflow-hidden">
                {/* User Info */}
                <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center gap-3">
                  {user?.avatar_url ? (
                    <img src={user.avatar_url} alt={user.full_name} className="w-10 h-10 rounded-full object-cover" />
                  ) : (
                    <div className="w-10 h-10 rounded-full bg-emerald-600 text-white font-bold flex items-center justify-center">
                      {(user?.full_name || 'U')[0].toUpperCase()}
                    </div>
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                      {user?.full_name}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400 truncate">{user?.email}</div>
                  </div>
                </div>

                {/* Quick Profile Links */}
                <div className="p-2 border-b border-slate-200 dark:border-slate-800 grid grid-cols-2 gap-1 text-xs">
                  <Link
                    to="/profile"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                  >
                    <UserIcon className="w-3.5 h-3.5" /> My Profile
                  </Link>
                  <Link
                    to="/saved"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                  >
                    <Bookmark className="w-3.5 h-3.5" /> Saved ({saved.length})
                  </Link>
                  <Link
                    to="/settings"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                  >
                    <Settings className="w-3.5 h-3.5" /> Account Settings
                  </Link>
                  <button
                    onClick={handleLogout}
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded hover:bg-rose-500/10 text-rose-600 dark:text-rose-400 text-left"
                  >
                    <LogOut className="w-3.5 h-3.5" /> Logout
                  </button>
                </div>

                {/* Recently Viewed Stocks */}
                <div className="p-3">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-emerald-500" /> Recently Viewed Stocks
                    </span>
                    <div className="flex items-center gap-2 text-[11px]">
                      {history.length > 0 && (
                        <button
                          onClick={clearHistory}
                          className="text-rose-500 hover:underline"
                        >
                          Clear
                        </button>
                      )}
                      <Link
                        to="/history"
                        onClick={() => setProfileOpen(false)}
                        className="text-emerald-600 dark:text-emerald-400 hover:underline"
                      >
                        View All
                      </Link>
                    </div>
                  </div>

                  <div className="max-h-56 overflow-y-auto space-y-1">
                    {history.length === 0 ? (
                      <div className="text-xs text-slate-500 py-3 text-center">
                        No stocks viewed yet. Click any company to record it here.
                      </div>
                    ) : (
                      history.slice(0, 12).map(h => (
                        <div
                          key={h.company_id}
                          className="flex items-center justify-between px-2 py-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 group"
                        >
                          <button
                            onClick={() => {
                              setProfileOpen(false);
                              navigate(`/company/${h.company_id}`);
                            }}
                            className="flex-1 text-left min-w-0"
                          >
                            <div className="flex items-center gap-2">
                              <span className="text-xs font-mono font-semibold text-slate-900 dark:text-white">
                                {h.company_id}
                              </span>
                              <span className="text-[11px] text-slate-500 truncate">{h.company_name}</span>
                            </div>
                            <div className="text-[10px] text-slate-400">
                              Viewed {formatShortTime(h.viewed_at)}
                            </div>
                          </button>
                          <div className="flex items-center gap-2 ml-2">
                            {h.price != null && (
                              <span className="text-[11px] font-mono text-slate-700 dark:text-slate-300 tabular-nums">
                                {formatINR(h.price)}
                              </span>
                            )}
                            <button
                              onClick={() => removeHistory(h.company_id)}
                              title="Remove from history"
                              className="opacity-60 group-hover:opacity-100 text-slate-400 hover:text-rose-500"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Three-Line Hamburger Menu (14 Options) */}
          <div ref={menuRef} className="relative">
            <button
              onClick={() => {
                setMenuOpen(!menuOpen);
                setProfileOpen(false);
              }}
              aria-label="Open Navigation Menu"
              className="p-2 rounded border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              <Menu className="w-4 h-4" />
            </button>

            {menuOpen && (
              <div className="absolute right-0 mt-2 w-64 bg-white dark:bg-[#111724] border border-slate-200 dark:border-slate-700 rounded shadow-2xl z-50 py-1.5 max-h-[80vh] overflow-y-auto">
                {hamburgerItems.map(item => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.to + item.label}
                      to={item.to}
                      onClick={() => setMenuOpen(false)}
                      className="flex items-center gap-2.5 px-4 py-2 text-xs font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      <Icon className="w-4 h-4 text-slate-400" />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
                <div className="my-1 border-t border-slate-200 dark:border-slate-800" />
                <button
                  onClick={handleLogout}
                  className="w-full flex items-center gap-2.5 px-4 py-2 text-xs font-medium text-rose-600 dark:text-rose-400 hover:bg-rose-500/10"
                >
                  <LogOut className="w-4 h-4" />
                  <span>Logout</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
