'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import dynamic from 'next/dynamic';

const MiniChart = dynamic(() => import('@/components/Chart'), { ssr: false });

const API = typeof window !== 'undefined' 
  ? `http://${window.location.hostname}:8002` 
  : 'http://localhost:8002';

const CATEGORIES = [
  { name: 'Analytics', slug: 'analytics' },
  { name: 'Artificial Intelligence', slug: 'artificial-intelligence' },
  { name: 'Community', slug: 'community' },
  { name: 'Content Creation', slug: 'content-creation' },
  { name: 'Crypto & Web3', slug: 'crypto-web3' },
  { name: 'Customer Support', slug: 'customer-support' },
  { name: 'Design Tools', slug: 'design-tools' },
  { name: 'Developer Tools', slug: 'developer-tools' },
  { name: 'E-commerce', slug: 'e-commerce' },
  { name: 'Education', slug: 'education' },
  { name: 'Entertainment', slug: 'entertainment' },
  { name: 'Fintech', slug: 'fintech' },
  { name: 'Games', slug: 'games' },
  { name: 'Green Tech', slug: 'green-tech' },
  { name: 'Health & Fitness', slug: 'health-fitness' },
  { name: 'IoT & Hardware', slug: 'iot-hardware' },
  { name: 'Legal', slug: 'legal' },
  { name: 'Marketplace', slug: 'marketplace' },
  { name: 'Mobile Apps', slug: 'mobile-apps' },
  { name: 'News & Magazines', slug: 'news-magazines' },
  { name: 'No-Code', slug: 'no-code' },
  { name: 'Productivity', slug: 'productivity' },
  { name: 'Real Estate', slug: 'real-estate' },
  { name: 'Recruiting & HR', slug: 'recruiting-hr' },
  { name: 'SaaS', slug: 'saas' },
  { name: 'Sales', slug: 'sales' },
  { name: 'Security', slug: 'security' },
  { name: 'Social Media', slug: 'social-media' },
  { name: 'Travel', slug: 'travel' },
  { name: 'Utilities', slug: 'utilities' }
];

function StartupCard({ s, onOpen }) {
  const rh = s.revenue_history || [];
  const growth = s.growth_rate || s.growth || null;
  const isPositive = !growth || !growth.includes('-');
  
  return (
    <div className="premium-card" onClick={() => onOpen(s)}>
      {s.for_sale && <div className="card-badge-right">FOR SALE</div>}
      <div className="card-header">
        <div className="card-avatar" style={{ overflow: 'hidden' }}>
          {s.logo_url ? (
            <img 
              src={s.logo_url} 
              alt={s.name} 
              style={{ width: '100%', height: '100%', objectFit: 'cover' }}
              onError={(e) => { e.target.style.display = 'none'; e.target.parentElement.innerText = s.name?.charAt(0); }}
            />
          ) : (
            s.name?.charAt(0) || '?'
          )}
        </div>
        <div className="card-title-group">
          <div className="card-name-row">
            <span className="card-name-premium">{s.name}</span>
          </div>
        </div>
      </div>

      <p className="card-desc-premium">
        {s.description || 'Verified SaaS product on TrustMRR monitoring engine.'}
      </p>

      <div className="metrics-grid">
        <div className="metric-col">
          <div className="metric-label">REVENUE (30D)</div>
          <div className="metric-main">{s.mrr || '$0'}</div>
          <div className="metric-sparkline">
            {rh.length > 0 && <MiniChart data={rh} color="#3b82f6" sparkline={true} />}
          </div>
        </div>
        <div className="metric-col with-separator">
          <div className="metric-label-row">
            <span className="metric-label">MRR</span>
            {growth && <span className={`growth-indicator ${isPositive ? 'pos' : 'neg'}`}>{isPositive ? '▲' : '▼'} {growth}</span>}
          </div>
          <div className="metric-main">{s.mrr || '$0'}</div>
          <div className="metric-sparkline">
            {rh.length > 0 && <MiniChart data={rh} color="#10b981" sparkline={true} />}
          </div>
        </div>
        <div className="metric-col with-separator">
          <div className="metric-label">TOTAL</div>
          <div className="metric-main">${s.all_time_revenue_usd?.toLocaleString() || s.all_time_revenue || '—'}</div>
          <div className="metric-sparkline">
            {rh.length > 0 && <MiniChart data={rh} color="#a855f7" sparkline={true} />}
          </div>
        </div>
      </div>
    </div>
  );
}

function DetailPanel({ s, onClose, onUpdate }) {
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (s.for_sale == null && !loading) {
      setLoading(true);
      fetch(`${API}/api/startups/deep-search?url=${encodeURIComponent(s.url)}`, { method: 'POST' })
        .then(res => res.json())
        .then(resp => {
           if (resp.status === 'ok' && onUpdate) {
               onUpdate(resp.data);
           }
           setLoading(false);
        })
        .catch(() => setLoading(false));
    }
  }, [s.url, s.for_sale]);

  const plans = s.pricing || [];
  const insights = s.value_proposition || s.problem_solved || s.target_audience;
  
  return (
    <div className="overlay" onClick={onClose}>
      <div className="side-panel-premium" onClick={e => e.stopPropagation()}>
        <button className="close-btn" onClick={onClose}>✕</button>
        
        <div className="detail-hero">
           <div className="hero-top">
              <div className="hero-avatar" style={{ overflow: 'hidden' }}>
                {s.logo_url ? (
                  <img 
                    src={s.logo_url} 
                    alt={s.name} 
                    style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                    onError={(e) => { e.target.style.display = 'none'; e.target.parentElement.innerText = s.name?.charAt(0); }}
                  />
                ) : (
                  s.name?.charAt(0)
                )}
              </div>
              <div>
                <h1 className="hero-title">{s.name}</h1>
                <div className="hero-meta">{s.category} • {s.location || 'Global'}</div>
              </div>
              {loading && <div className="sale-badge-large" style={{background: '#f59e0b', color: '#fff'}}>🔍 DEEP SEARCHING...</div>}
              {s.for_sale && <div className="sale-badge-large">FOR SALE</div>}
           </div>
           <p className="hero-desc">{s.description}</p>
        </div>

        {/* ── Listing Intelligence ── */}
        {s.for_sale && (
          <div className="info-block">
            <h3>Listing Intelligence</h3>
            <div className="metrics-summary" style={{ marginBottom: '1.5rem' }}>
              <div className="summary-card">
                <label>Asking Price</label>
                <div className="val" style={{ color: 'var(--green)' }}>${s.asking_price_usd?.toLocaleString() || '—'}</div>
              </div>
              <div className="summary-card">
                <label>Revenue Multiple</label>
                <div className="val">{s.revenue_multiple ? `${s.revenue_multiple}x` : '—'}</div>
              </div>
              <div className="summary-card">
                <label>Recent Interest</label>
                <div className="val" style={{ fontSize: '1.1rem' }}>👥 {s.buyers || 0} Buyers • {s.offers || 0} Offers</div>
              </div>
            </div>
          </div>
        )}

        <div className="metrics-summary">
           <div className="summary-card">
              <label>Estimated MRR</label>
              <div className="val">{s.mrr}</div>
           </div>
           <div className="summary-card">
              <label>All-Time Revenue</label>
              <div className="val" style={{ color: 'var(--accent)' }}>${s.all_time_revenue_usd?.toLocaleString() || s.all_time_revenue || '—'}</div>
           </div>
           <div className="summary-card">
              <label>Global Rank</label>
              <div className="val">{s.rank || '—'}</div>
           </div>
        </div>

        {s.revenue_history?.length > 0 && (
          <div className="detail-chart-large">
            <MiniChart data={s.revenue_history} />
          </div>
        )}

        <div className="info-sections">
           {/* ── Market Insights ── */}
           {insights && (
             <div className="info-block">
                <h3>Market Insights</h3>
                <div className="insights-deep">
                   {s.value_proposition && (
                     <div className="insight-item">
                        <label>Value Proposition</label>
                        <p>{s.value_proposition}</p>
                     </div>
                   )}
                   {s.problem_solved && (
                     <div className="insight-item">
                        <label>Problem Solved</label>
                        <p>{s.problem_solved}</p>
                     </div>
                   )}
                   {s.target_audience && (
                     <div className="insight-tag">🎯 Audience: {s.target_audience}</div>
                   )}
                </div>
             </div>
           )}

           {/* ── Pricing Architecture ── */}
           {plans.length > 0 && (
             <div className="info-block">
                <h3>Pricing Architecture</h3>
                <div className="pricing-grid-mini">
                   {plans.map((p, i) => (
                     <div key={i} className="price-tier-card">
                        <div className="tier-name">{p.name || p.title}</div>
                        <div className="tier-price">${p.priceMonthly || p.price || 0}<span>/mo</span></div>
                     </div>
                   ))}
                </div>
             </div>
           )}

           <div className="info-block">
              <h3>Founder Discovery</h3>
              <div className="founder-row">
                 <div className="founder-info">
                    <div className="f-name">{s.founder_name || 'Anonymous Founder'}</div>
                    <div className="f-handle">@{s.founder_handle || 'verified'}</div>
                 </div>
                 {s.founder_followers && <div className="f-followers">{s.founder_followers} followers</div>}
              </div>
           </div>

           {(s.tech_stack?.length > 0 || s.tech_stack_frontend) && (
              <div className="info-block">
                <h3>Intelligence: Tech Stack</h3>
                <div className="stack-group">
                   {s.tech_stack?.length > 0 ? (
                     <div className="stack-cloud">
                        {s.tech_stack.map((t, i) => (
                          <span key={i} className="stack-tag">{t.name}</span>
                        ))}
                     </div>
                   ) : (
                     <>
                        {s.tech_stack_frontend && <div className="stack-item"><span>Frontend</span>{s.tech_stack_frontend}</div>}
                        {s.tech_stack_backend && <div className="stack-item"><span>Backend</span>{s.tech_stack_backend}</div>}
                     </>
                   )}
                </div>
              </div>
           )}

           <div className="info-block">
              <h3>Market Metrics</h3>
              <div className="insights-grid">
                 <div className="insight-tag">📅 Founded: {s.founded || '—'}</div>
                 <div className="insight-tag">👥 Users: {s.users?.toLocaleString() || '—'}</div>
                 <div className="insight-tag">🏢 Type: {s.business_type || 'B2B'}</div>
                 {s.profit_margin && <div className="insight-tag">💰 Profit: {s.profit_margin}</div>}
                 <div className="insight-tag">🎯 Verified: {s.verification_source || s.chart_source || 'TrustMRR'}</div>
              </div>
           </div>
        </div>

        <a href={s.url} target="_blank" className="visit-btn-premium">Visit Verified Listing</a>
      </div>
    </div>
  );
}

function TrendsView({ trends }) {
  if (!trends) return <div className="empty-premium"><p>Assembling growth Intelligence...</p></div>;
  return (
    <div className="trends-grid-premium">
      <div className="trend-card">
        <div className="card-title">🏆 Top Performers (MRR)</div>
        {trends.top_performers?.map((t, i) => (
          <div className="trend-row-premium" key={i}>
            <span className="t-name">{t.name}</span>
            <span className="t-val">{t.mrr}</span>
          </div>
        ))}
      </div>
      <div className="trend-card" style={{ gridColumn: 'span 2' }}>
        <div className="card-title">🏷️ Niche Saturation</div>
        <div className="cat-cloud">
          {trends.categories?.filter(c => c.category && c.category.length < 40).map((c, i) => (
            <span key={i} className="cat-pill">
              {c.category} <b>{c.count}</b>
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [view, setView] = useState('search'); 
  const [keyword, setKeyword] = useState('');
  const [minMrr, setMinMrr] = useState('');
  const [foundedYear, setFoundedYear] = useState('');
  const [pages, setPages] = useState('10');

  const [scraping, setScraping] = useState(false);
  const [progress, setProgress] = useState([]);
  const [startups, setStartups] = useState([]);
  const [history, setHistory] = useState([]);
  const [trends, setTrends] = useState(null);
  const [resultCount, setResultCount] = useState(null);
  const [selectedStartup, setSelectedStartup] = useState(null);

  const updateStartup = (updatedS) => {
    setStartups(prev => prev.map(item => item.id === updatedS.id ? updatedS : item));
    setSelectedStartup(updatedS);
  };

  const pollRef = useRef(null);

  const fetchHistory = useCallback(async () => {
    try {
      const r = await fetch(`${API}/api/history`);
      const d = await r.json();
      setHistory(d.history || []);
    } catch {}
  }, []);

  const fetchTrends = useCallback(async () => {
    try {
      const r = await fetch(`${API}/api/trends`);
      const d = await r.json();
      setTrends(d);
    } catch {}
  }, []);

  const fetchStartups = useCallback(async (kw) => {
    try {
      const params = new URLSearchParams();
      if (kw) params.set('keyword', kw);
      if (minMrr) params.set('min_mrr', minMrr);
      if (foundedYear) params.set('year', foundedYear);
      const res = await fetch(`${API}/api/startups?${params}`);
      const data = await res.json();
      setStartups(data.startups || []);
      setResultCount(data.count);
    } catch {}
  }, [minMrr, foundedYear]);

  useEffect(() => {
    fetchHistory();
    fetchTrends();
    fetchStartups();
  }, [fetchHistory, fetchTrends, fetchStartups]);

  const pollStatus = useCallback(async () => {
    try {
      const r = await fetch(`${API}/api/search/status`);
      const d = await r.json();
      setProgress(d.progress || []);

      if (!d.running && d.done) {
        clearInterval(pollRef.current);
        setScraping(false);
        fetchStartups(keyword);
        fetchHistory();
      }
    } catch {
      clearInterval(pollRef.current);
      setScraping(false);
    }
  }, [keyword, fetchStartups, fetchHistory]);

  const triggerSearch = async (kw) => {
    setScraping(true);
    setProgress(['Initializing deep engine...']);
    setView('search');

    const params = new URLSearchParams();
    if (kw) params.set('keyword', kw);
    if (minMrr) params.set('min_mrr', minMrr);
    if (foundedYear) params.set('founded_year', foundedYear);
    params.set('pages', pages);

    await fetch(`${API}/api/search?${params}`, { method: 'POST' });
    pollRef.current = setInterval(pollStatus, 2000);
  };

  return (
    <div className="app-premium">
      <aside className="sidebar-premium">
        <div className="logo-premium">
          <h1>RADAR</h1>
          <p>SAAS INTELLIGENCE ENGINE</p>
        </div>
        
        <nav className="nav-premium">
           <button className={`nav-link ${view === 'search' ? 'active' : ''}`} onClick={() => setView('search')}>🔭 Explorer</button>
           <button className={`nav-link ${view === 'trends' ? 'active' : ''}`} onClick={() => setView('trends')}>⚡ Trends</button>
        </nav>

        <div className="nav-cat-group">
           <div className="label">Niches</div>
           <div className="cat-scroll">
              {CATEGORIES.map((c, i) => (
                <button key={i} className="cat-link" onClick={() => { setKeyword(c.slug); triggerSearch(c.slug); }}>{c.name}</button>
              ))}
           </div>
        </div>
      </aside>

      <main className="main-viewport">
        <header className="top-search-panel">
           <form className="search-form-premium" onSubmit={(e) => { e.preventDefault(); triggerSearch(keyword); }}>
              <input 
                type="text" 
                placeholder="Search niche, tech stack, or founder..."
                value={keyword}
                onChange={e => setKeyword(e.target.value)}
              />
              <div className="filters-row">
                 <input type="number" placeholder="Min MRR" value={minMrr} onChange={e => setMinMrr(e.target.value)} />
                 <input type="text" placeholder="Year" value={foundedYear} onChange={e => setFoundedYear(e.target.value)} maxLength={4} />
                 <button type="submit" className="scan-btn" disabled={scraping}>
                    {scraping ? 'Analyzing...' : '⚡ Deep Scan'}
                 </button>
              </div>
           </form>
           {scraping && <div className="status-toast">{progress[progress.length-1]}</div>}
        </header>

        <div className="scroll-content">
           {view === 'trends' ? (
             <TrendsView trends={trends} />
           ) : (
             <div className="cards-grid-premium">
                {startups.map((s, i) => <StartupCard key={i} s={s} onOpen={setSelectedStartup} />)}
                {startups.length === 0 && !scraping && <div className="empty-state">No startups loaded. Start a deep scan.</div>}
             </div>
           )}
        </div>
      </main>

      {selectedStartup && <DetailPanel s={selectedStartup} onClose={() => setSelectedStartup(null)} onUpdate={updateStartup} />}
    </div>
  );
}
