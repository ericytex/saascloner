import { useState, useEffect } from 'react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';

export default function MiniChart({ data }) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  if (!mounted || !data || data.length === 0) return (
    <div style={{ height: '100%', minHeight: '60px', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.75rem', color: 'rgba(240,244,248,0.3)' }}>
       No chart data
    </div>
  );

  const gradId = `grad-${Math.random().toString(36).slice(2,6)}`;
  return (
    <div style={{ width: '100%', height: '100%', minHeight: '60px', position: 'relative', overflow: 'hidden' }}>
      <ResponsiveContainer width="99%" height="100%" debounce={100} minWidth={0} minHeight={0}>
        <AreaChart data={data} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#a78bfa" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#a78bfa" stopOpacity={0} />
            </linearGradient>
          </defs>
          <Area type="monotone" dataKey="revenue" stroke="#a78bfa" strokeWidth={3}
            fill={`url(#${gradId})`} dot={false} isAnimationActive={false} />

          <Tooltip
            contentStyle={{ background: '#1a1d2e', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '8px', fontSize: '0.75rem' }}
            itemStyle={{ color: '#63b3ed' }}
            formatter={(v) => [`$${v?.toLocaleString()}`, 'Revenue']}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
