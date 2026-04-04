import { useState, useEffect } from 'react';
import { AreaChart, Area, Tooltip, ResponsiveContainer } from 'recharts';

export default function MiniChart({ data, color = '#d946ef', sparkline = false }) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  if (!mounted || !data || data.length === 0) return (
    <div style={{ height: '100%', minHeight: sparkline ? '40px' : '60px', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.75rem', color: 'rgba(255,255,255,0.2)' }}>
       {sparkline ? '—' : 'Pending telemetry'}
    </div>
  );

  const gradId = `grad-${Math.random().toString(36).slice(2,6)}`;
  const shadowId = `shadow-${Math.random().toString(36).slice(2,6)}`;
  
  return (
    <div style={{ width: '100%', height: '100%', minHeight: sparkline ? '40px' : '120px', position: 'relative' }}>
      <div style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: sparkline ? 0 : 10, right: 0, bottom: 0, left: 0 }}>
            <defs>
              <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity={sparkline ? 0.4 : 0.6} />
                <stop offset="100%" stopColor={color} stopOpacity={0} />
              </linearGradient>
              {!sparkline && (
                <filter id={shadowId} height="200%">
                  <feDropShadow dx="0" dy="8" stdDeviation="6" floodColor={color} floodOpacity="0.4" />
                </filter>
              )}
            </defs>
            <Area 
              type="monotone" 
              dataKey="revenue" 
              stroke={color} 
              strokeWidth={sparkline ? 2 : 4}
              strokeLinecap="round"
              fill={`url(#${gradId})`} 
              dot={false} 
              activeDot={sparkline ? false : { r: 6, fill: '#fff', stroke: color, strokeWidth: 3 }}
              isAnimationActive={true}
              animationDuration={1500}
              filter={sparkline ? '' : `url(#${shadowId})`}
            />
            {!sparkline && (
              <Tooltip
                contentStyle={{ 
                  background: 'rgba(10, 12, 24, 0.85)', 
                  backdropFilter: 'blur(16px)',
                  border: '1px solid rgba(255,255,255,0.1)', 
                  borderRadius: '12px', 
                  fontSize: '0.8rem',
                  boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
                  color: '#fff'
                }}
                itemStyle={{ color, fontWeight: 800 }}
                labelStyle={{ color: 'rgba(255,255,255,0.5)', marginBottom: '4px' }}
                formatter={(v) => [`$${v?.toLocaleString()}`, 'Monthly Revenue']}
                cursor={{ stroke: 'rgba(255,255,255,0.1)', strokeWidth: 2, strokeDasharray: '4 4' }}
              />
            )}
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
