import { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { getATMTermStructure, getSkewMetrics, getVolRegime } from '../services/api';
import { useInstrument } from '../context/InstrumentContext';
import { AlertTriangle, RefreshCw, TrendingUp, Activity } from 'lucide-react';

function RiskAnalytics() {
    const { instrument } = useInstrument();
    const [loading, setLoading] = useState(true);

    const [atmData, setAtmData] = useState(null);
    const [skewData, setSkewData] = useState([]);
    const [regimeData, setRegimeData] = useState(null);

    useEffect(() => {
        fetchAllData();
    }, [instrument]);

    const fetchAllData = async () => {
        setLoading(true);
        try {
            const [atm, skew, regime] = await Promise.all([
                getATMTermStructure(instrument).catch(() => null),
                getSkewMetrics(instrument).catch(() => []),
                getVolRegime(instrument).catch(() => null),
            ]);

            setAtmData(atm);
            setSkewData(skew);
            setRegimeData(regime);
        } catch (err) {
            console.error('Failed to fetch risk data:', err);
        } finally {
            setLoading(false);
        }
    };

    const formatPercent = (value) => {
        if (value === null || value === undefined) return '--';
        return `${(value * 100).toFixed(2)}%`;
    };

    const getRegimeColor = (regime) => {
        const colors = {
            LOW: 'text-bullish',
            NORMAL: 'text-primary',
            ELEVATED: 'text-simulation',
            HIGH: 'text-bearish',
            EXTREME: 'text-destructive',
        };
        return colors[regime] || 'text-muted-foreground';
    };

    const getRegimeBorderColor = (regime) => {
        const colors = {
            LOW: 'border-bullish',
            NORMAL: 'border-primary',
            ELEVATED: 'border-simulation',
            HIGH: 'border-bearish',
            EXTREME: 'border-destructive',
        };
        return colors[regime] || 'border-border';
    };

    const getRegimeDescription = (regime) => {
        const descriptions = {
            LOW: 'Markets are calm with low implied volatility',
            NORMAL: 'Volatility within typical trading range',
            ELEVATED: 'Increased uncertainty or event risk',
            HIGH: 'Significant market stress detected',
            EXTREME: 'Crisis-level volatility - exercise caution',
        };
        return descriptions[regime] || '';
    };

    return (
        <div className="space-y-6 animate-fade-in">
            {/* Header */}
            <div className="flex justify-between items-start">
                <div>
                    <h1 className="text-2xl font-semibold tracking-tight text-foreground flex items-center gap-2">
                        <AlertTriangle className="text-simulation" />
                        Risk Analytics
                    </h1>
                    <p className="text-sm text-muted-foreground">Volatility regime analysis and risk metrics</p>
                </div>

                <button
                    onClick={fetchAllData}
                    className="flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground rounded-sm text-sm font-medium hover:bg-primary/90 transition-colors"
                >
                    <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                    Refresh
                </button>
            </div>

            {loading ? (
                <div className="card flex items-center justify-center h-64">
                    <RefreshCw size={24} className="animate-spin text-primary" />
                </div>
            ) : (
                <>
                    {/* Regime Card */}
                    {regimeData && (
                        <div className={`card border-l-4 ${getRegimeBorderColor(regimeData.regime)}`}>
                            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                                <div>
                                    <p className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold mb-1">Current Volatility Regime</p>
                                    <div className={`text-3xl font-bold font-mono ${getRegimeColor(regimeData.regime)}`}>
                                        {regimeData.regime}
                                    </div>
                                    <p className="text-sm text-muted-foreground mt-2">
                                        {getRegimeDescription(regimeData.regime)}
                                    </p>
                                </div>

                                <div className="flex gap-8">
                                    <div className="text-right">
                                        <p className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold">ATM Vol</p>
                                        <div className="text-2xl font-bold font-mono-data text-bullish">
                                            {formatPercent(regimeData.current_atm_vol)}
                                        </div>
                                    </div>

                                    {regimeData.historical_percentile !== null && (
                                        <div className="text-right">
                                            <p className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold">Percentile</p>
                                            <div className="text-2xl font-bold font-mono-data text-foreground">
                                                {(regimeData.historical_percentile * 100).toFixed(0)}th
                                            </div>
                                        </div>
                                    )}
                                </div>
                            </div>
                        </div>
                    )}

                    {/* Charts Grid */}
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                        {/* Term Structure */}
                        <div className="card p-4">
                            <div className="flex items-center gap-2 mb-4">
                                <TrendingUp size={16} className="text-bullish" />
                                <h3 className="text-sm font-medium text-foreground">ATM Term Structure</h3>
                            </div>
                            {atmData ? (
                                <Plot
                                    data={[{
                                        x: atmData.expiries,
                                        y: atmData.vols.map(v => v * 100),
                                        type: 'scatter',
                                        mode: 'lines+markers',
                                        fill: 'tozeroy',
                                        fillcolor: 'hsla(155, 100%, 47%, 0.1)',
                                        line: { color: 'hsl(155, 100%, 47%)', width: 3 },
                                        marker: { size: 8, color: 'hsl(155, 100%, 47%)' },
                                    }]}
                                    layout={{
                                        autosize: true,
                                        height: 280,
                                        paper_bgcolor: 'transparent',
                                        plot_bgcolor: 'transparent',
                                        font: { color: 'hsl(215, 15%, 55%)', family: 'Inter' },
                                        xaxis: {
                                            title: 'Days to Expiry',
                                            gridcolor: 'hsl(220, 15%, 18%)',
                                            tickfont: { family: 'JetBrains Mono' },
                                        },
                                        yaxis: {
                                            title: 'ATM IV (%)',
                                            gridcolor: 'hsl(220, 15%, 18%)',
                                            tickfont: { family: 'JetBrains Mono' },
                                        },
                                        margin: { t: 10, r: 20, b: 50, l: 60 },
                                        annotations: atmData.is_contango ? [{
                                            x: atmData.expiries[atmData.expiries.length - 1],
                                            y: atmData.vols[atmData.vols.length - 1] * 100,
                                            text: 'Contango',
                                            showarrow: false,
                                            font: { color: 'hsl(155, 100%, 47%)', size: 11 },
                                        }] : [{
                                            x: atmData.expiries[0],
                                            y: atmData.vols[0] * 100,
                                            text: 'Backwardation',
                                            showarrow: false,
                                            font: { color: 'hsl(38, 92%, 50%)', size: 11 },
                                        }],
                                    }}
                                    config={{ displayModeBar: false }}
                                    useResizeHandler
                                    style={{ width: '100%' }}
                                />
                            ) : (
                                <div className="flex items-center justify-center h-64 text-muted-foreground">
                                    No term structure data
                                </div>
                            )}
                        </div>

                        {/* Skew Chart */}
                        <div className="card p-4">
                            <div className="flex items-center gap-2 mb-4">
                                <Activity size={16} className="text-primary" />
                                <h3 className="text-sm font-medium text-foreground">Skew Profile</h3>
                            </div>
                            {skewData.length > 0 ? (
                                <Plot
                                    data={[
                                        {
                                            x: skewData.map(s => s.days_to_expiry),
                                            y: skewData.map(s => (s.skew_25d || 0) * 100),
                                            type: 'bar',
                                            name: '25D Skew',
                                            marker: { color: 'hsl(217, 91%, 60%)' },
                                        },
                                        {
                                            x: skewData.map(s => s.days_to_expiry),
                                            y: skewData.map(s => (s.butterfly || 0) * 100),
                                            type: 'scatter',
                                            mode: 'lines+markers',
                                            name: 'Butterfly',
                                            yaxis: 'y2',
                                            line: { color: 'hsl(38, 92%, 50%)', width: 2 },
                                            marker: { size: 6 },
                                        },
                                    ]}
                                    layout={{
                                        autosize: true,
                                        height: 280,
                                        paper_bgcolor: 'transparent',
                                        plot_bgcolor: 'transparent',
                                        font: { color: 'hsl(215, 15%, 55%)', family: 'Inter' },
                                        legend: { orientation: 'h', y: -0.25, font: { size: 10 } },
                                        xaxis: {
                                            title: 'Days to Expiry',
                                            gridcolor: 'hsl(220, 15%, 18%)',
                                            tickfont: { family: 'JetBrains Mono' },
                                        },
                                        yaxis: {
                                            title: 'Skew (%)',
                                            gridcolor: 'hsl(220, 15%, 18%)',
                                            side: 'left',
                                            tickfont: { family: 'JetBrains Mono' },
                                        },
                                        yaxis2: {
                                            title: 'Butterfly (%)',
                                            overlaying: 'y',
                                            side: 'right',
                                            gridcolor: 'transparent',
                                            tickfont: { family: 'JetBrains Mono' },
                                        },
                                        margin: { t: 10, r: 60, b: 70, l: 60 },
                                    }}
                                    config={{ displayModeBar: false }}
                                    useResizeHandler
                                    style={{ width: '100%' }}
                                />
                            ) : (
                                <div className="flex items-center justify-center h-64 text-muted-foreground">
                                    No skew data
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Skew Table */}
                    <div className="card p-0 overflow-hidden">
                        <div className="px-4 py-3 bg-secondary border-b border-border">
                            <h3 className="text-sm font-medium text-foreground">Detailed Skew Metrics</h3>
                        </div>
                        <div className="overflow-x-auto">
                            <table className="w-full text-sm">
                                <thead className="bg-card border-b border-border">
                                    <tr>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Expiry</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">DTE</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">25D Skew</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">10D Skew</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Butterfly</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Risk Reversal</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {skewData.length === 0 ? (
                                        <tr>
                                            <td colSpan={6} className="text-center py-12 text-muted-foreground">
                                                No skew data available
                                            </td>
                                        </tr>
                                    ) : (
                                        skewData.map(s => (
                                            <tr key={s.expiry} className="border-b border-border hover:bg-secondary/50 transition-colors">
                                                <td className="px-4 py-3 font-mono-data text-foreground">{s.expiry}</td>
                                                <td className="px-4 py-3 font-mono-data text-muted-foreground">{s.days_to_expiry}</td>
                                                <td className={`px-4 py-3 font-mono-data font-medium ${s.skew_25d >= 0 ? 'text-bullish' : 'text-bearish'}`}>
                                                    {formatPercent(s.skew_25d)}
                                                </td>
                                                <td className="px-4 py-3 font-mono-data text-foreground">{formatPercent(s.skew_10d)}</td>
                                                <td className="px-4 py-3 font-mono-data text-foreground">{formatPercent(s.butterfly)}</td>
                                                <td className={`px-4 py-3 font-mono-data font-medium ${s.risk_reversal >= 0 ? 'text-bullish' : 'text-bearish'}`}>
                                                    {formatPercent(s.risk_reversal)}
                                                </td>
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </>
            )}
        </div>
    );
}

export default RiskAnalytics;
