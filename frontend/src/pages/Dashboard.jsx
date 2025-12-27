import React, { useState, useEffect } from 'react';
import { useInstrument } from '../context/InstrumentContext';
import { ArrowUpRight, ArrowDownRight, Activity, Zap, BarChart2, TrendingUp } from 'lucide-react';
import { getATMTermStructure, getSkewMetrics } from '../services/api';

const StatCard = ({ label, value, subValue, trend, type = "neutral" }) => {
    const isPositive = trend === 'up';
    const isNegative = trend === 'down';

    // Determine trend color
    let trendColor = "text-gray-400";
    if (type === 'bullish' || (type === 'auto' && isPositive)) trendColor = "text-brand-green";
    if (type === 'bearish' || (type === 'auto' && isNegative)) trendColor = "text-brand-red";

    return (
        <div className="card flex flex-col justify-between h-32 hover:border-white/20 transition-colors group">
            <div className="flex justify-between items-start">
                <span className="text-[10px] uppercase tracking-widest text-gray-400 font-semibold">{label}</span>
                {type !== 'neutral' && (
                    <span className={`p-1 rounded-full bg-white/5 ${trendColor}`}>
                        {isPositive ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
                    </span>
                )}
            </div>

            <div>
                <div className="flex items-baseline gap-2">
                    <span className="text-3xl font-mono font-medium text-white tracking-tighter">
                        {value}
                    </span>
                    {subValue && (
                        <span className={`text-xs font-mono ${trendColor}`}>
                            {isPositive ? '+' : ''}{subValue}
                        </span>
                    )}
                </div>
            </div>
        </div>
    );
};

const Dashboard = () => {
    const { instrument } = useInstrument();
    const [loading, setLoading] = useState(true);
    const [stats, setStats] = useState({
        spot: "---",
        spotChange: "---",
        atmVol: "---",
        atmVolChange: "---",
        regime: "---",
        skew: "---"
    });

    // Load data
    useEffect(() => {
        const loadDashboardData = async () => {
            setLoading(true);
            try {
                // In a real scenario, we'd hit a dedicated dashboard endpoint.
                // For now, we fetch ATM structure to get Spot & ATM vol
                const termData = await getATMTermStructure(instrument);
                // And skew metrics
                // const skewData = await getSkewMetrics(instrument);

                if (termData) {
                    // Extract implied info
                    const spot = termData.spot_price;
                    const atm = termData.vols && termData.vols.length > 0 ? (termData.vols[0] * 100).toFixed(2) : "0.00";

                    setStats({
                        spot: spot.toFixed(2),
                        spotChange: "0.45%", // Mocked for demo
                        atmVol: `${atm}%`,
                        atmVolChange: "-1.2%", // Mocked
                        regime: "NORMAL", // Mocked
                        skew: "-2.5%" // Mocked
                    });
                }
            } catch (err) {
                console.error("Dashboard data load failed", err);
            } finally {
                setLoading(false);
            }
        };

        loadDashboardData();
    }, [instrument]);

    return (
        <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
            {/* Page Header */}
            <div>
                <h1 className="text-2xl font-semibold tracking-tight text-white mb-1">Dashboard Overview</h1>
                <p className="text-sm text-gray-400">Real-time volatility analytics for <span className="text-brand-green font-mono">{instrument}</span> index options</p>
            </div>

            {/* Hero Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <StatCard
                    label="Spot Price"
                    value={stats.spot}
                    subValue={stats.spotChange}
                    trend="up"
                    type="auto"
                />
                <StatCard
                    label="ATM Volatility"
                    value={stats.atmVol}
                    subValue={stats.atmVolChange}
                    trend="down"
                    type="auto"
                />
                <div className="card flex flex-col justify-between h-32 relative overflow-hidden group">
                    <div className="absolute top-0 right-0 p-3 opacity-10 group-hover:opacity-20 transition-opacity">
                        <Activity size={48} className="text-brand-amber" />
                    </div>
                    <span className="text-[10px] uppercase tracking-widest text-gray-400 font-semibold">Vol Regime</span>
                    <div className="mt-auto">
                        <div className="text-2xl font-mono font-medium text-white mb-1">{stats.regime}</div>
                        <div className="w-full bg-white/10 h-1 mt-2 rounded-full overflow-hidden">
                            <div className="bg-brand-amber w-[45%] h-full"></div>
                        </div>
                        <span className="text-[10px] text-gray-500 mt-1 block">45th Percentile (Historical)</span>
                    </div>
                </div>

                <StatCard
                    label="25D Skew"
                    value={stats.skew}
                    subValue={null}
                    trend="neutral"
                    type="neutral"
                />
            </div>

            {/* Main Content Split */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 h-[400px]">
                {/* Chart 1: Term Structure */}
                <div className="card h-full flex flex-col">
                    <div className="flex justify-between items-center mb-4">
                        <h3 className="text-sm font-medium text-white flex items-center gap-2">
                            <TrendingUp size={16} className="text-brand-blue" />
                            ATM Term Structure
                        </h3>
                    </div>
                    <div className="flex-1 flex items-center justify-center bg-black/20 rounded border border-white/5 relative overflow-hidden">
                        {/* Placeholder for Recharts/Plotly */}
                        <div className="absolute inset-0 flex items-center justify-center text-gray-500 text-xs font-mono">
                            {/* In real implementation, render <ResponsiveContainer>... here */}
                            <BarChart2 size={32} className="mb-2 opacity-50" />
                            <span>No term structure data available</span>
                        </div>
                    </div>
                </div>

                {/* Chart 2: Skew */}
                <div className="card h-full flex flex-col">
                    <div className="flex justify-between items-center mb-4">
                        <h3 className="text-sm font-medium text-white flex items-center gap-2">
                            <BarChart2 size={16} className="text-brand-green" />
                            Skew by Expiry
                        </h3>
                    </div>
                    <div className="flex-1 flex items-center justify-center bg-black/20 rounded border border-white/5 relative overflow-hidden">
                        <div className="absolute inset-0 flex items-center justify-center text-gray-500 text-xs font-mono">
                            <BarChart2 size={32} className="mb-2 opacity-50" />
                            <span>No skew data available</span>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default Dashboard;
