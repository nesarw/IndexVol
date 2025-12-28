import { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { getVolatilitySmile } from '../services/api';
import { useInstrument } from '../context/InstrumentContext';
import { TrendingUp, RefreshCw } from 'lucide-react';

function VolatilitySmile() {
    const { instrument } = useInstrument();
    const [loading, setLoading] = useState(true);
    const [smileData, setSmileData] = useState([]);
    const [selectedExpiries, setSelectedExpiries] = useState([]);

    useEffect(() => {
        fetchSmileData();
    }, [instrument]);

    const fetchSmileData = async () => {
        setLoading(true);
        try {
            const data = await getVolatilitySmile(instrument);
            setSmileData(data);
            // Select first 3 expiries by default
            if (data.length > 0) {
                setSelectedExpiries(data.slice(0, 3).map(d => d.expiry));
            }
        } catch (err) {
            console.error('Failed to fetch smile data:', err);
            setSmileData([]);
        } finally {
            setLoading(false);
        }
    };

    const toggleExpiry = (expiry) => {
        setSelectedExpiries(prev => {
            if (prev.includes(expiry)) {
                return prev.filter(e => e !== expiry);
            }
            return [...prev, expiry];
        });
    };

    const getSmileTraces = () => {
        const colors = ['hsl(155, 100%, 47%)', 'hsl(217, 91%, 60%)', 'hsl(38, 92%, 50%)', 'hsl(0, 85%, 60%)', 'hsl(262, 80%, 65%)', 'hsl(330, 80%, 60%)'];

        return smileData
            .filter(s => selectedExpiries.includes(s.expiry))
            .map((smile, idx) => ({
                x: smile.strikes,
                y: smile.ivs.map(v => v * 100),
                type: 'scatter',
                mode: 'lines+markers',
                name: `${smile.days_to_expiry}D (${smile.expiry})`,
                line: { color: colors[idx % colors.length], width: 2 },
                marker: { size: 5 },
            }));
    };

    const formatPercent = (value) => {
        if (value === null || value === undefined) return '--';
        return `${(value * 100).toFixed(2)}%`;
    };

    return (
        <div className="space-y-6 animate-fade-in">
            {/* Header */}
            <div className="flex justify-between items-start">
                <div>
                    <h1 className="text-2xl font-semibold tracking-tight text-foreground flex items-center gap-2">
                        <TrendingUp className="text-primary" />
                        Volatility Smile
                    </h1>
                    <p className="text-sm text-muted-foreground">Implied volatility across strikes for each expiry</p>
                </div>

                <button
                    onClick={fetchSmileData}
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
            ) : smileData.length === 0 ? (
                <div className="card flex flex-col items-center justify-center h-64 text-muted-foreground">
                    <TrendingUp size={48} className="opacity-20 mb-4" />
                    <p>No smile data available. Run data processing pipeline first.</p>
                </div>
            ) : (
                <>
                    {/* Expiry Selector */}
                    <div className="flex flex-wrap gap-2">
                        {smileData.map(smile => (
                            <button
                                key={smile.expiry}
                                className={`px-3 py-1.5 rounded-sm text-xs font-mono font-medium border transition-all
                                    ${selectedExpiries.includes(smile.expiry)
                                        ? 'bg-primary/10 border-primary text-primary'
                                        : 'bg-card border-border text-muted-foreground hover:border-primary/50'
                                    }`}
                                onClick={() => toggleExpiry(smile.expiry)}
                            >
                                {smile.days_to_expiry}D - {smile.expiry}
                            </button>
                        ))}
                    </div>

                    {/* Main Smile Chart */}
                    <div className="card p-4 relative chart-with-header">
                        <h3 className="text-sm font-medium text-foreground mb-4">IV vs Strike</h3>
                        <div className="relative">
                            <Plot
                                data={getSmileTraces()}
                                layout={{
                                    autosize: true,
                                    height: 400,
                                    paper_bgcolor: 'transparent',
                                    plot_bgcolor: 'transparent',
                                    font: { color: 'hsl(215, 15%, 55%)', family: 'Inter' },
                                    legend: {
                                        orientation: 'h',
                                        y: -0.2,
                                        font: { size: 11 },
                                    },
                                    xaxis: {
                                        title: 'Strike Price',
                                        gridcolor: 'hsl(220, 15%, 18%)',
                                        zerolinecolor: 'hsl(220, 15%, 18%)',
                                        tickfont: { family: 'JetBrains Mono' },
                                    },
                                    yaxis: {
                                        title: 'Implied Volatility (%)',
                                        gridcolor: 'hsl(220, 15%, 18%)',
                                        zerolinecolor: 'hsl(220, 15%, 18%)',
                                        tickfont: { family: 'JetBrains Mono' },
                                    },
                                    margin: { t: 50, r: 20, b: 100, l: 60 },
                                    hovermode: 'x unified',
                                    modebar: {
                                        bgcolor: 'transparent',
                                        color: '#6b7280',
                                        activecolor: '#10b981',
                                        orientation: 'h'
                                    }
                                }}
                                config={{
                                    displayModeBar: true,
                                    displaylogo: false,
                                    modeBarButtonsToRemove: ['toImage', 'sendDataToCloud'],
                                    responsive: true
                                }}
                                useResizeHandler
                                style={{ width: '100%' }}
                            />
                        </div>
                    </div>

                    {/* Smile Metrics Table */}
                    <div className="card p-0 overflow-hidden">
                        <div className="px-4 py-3 bg-secondary border-b border-border">
                            <h3 className="text-sm font-medium text-foreground">Smile Metrics by Expiry</h3>
                        </div>
                        <div className="overflow-x-auto">
                            <table className="w-full text-sm">
                                <thead className="bg-card border-b border-border">
                                    <tr>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Expiry</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">DTE</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">ATM Strike</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">ATM Vol</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">25D Skew</th>
                                        <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Butterfly</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {smileData.map(smile => (
                                        <tr key={smile.expiry} className="border-b border-border hover:bg-secondary/50 transition-colors">
                                            <td className="px-4 py-3 font-mono-data text-foreground">{smile.expiry}</td>
                                            <td className="px-4 py-3 font-mono-data text-muted-foreground">{smile.days_to_expiry}</td>
                                            <td className="px-4 py-3 font-mono-data text-foreground">{smile.atm_strike?.toLocaleString('en-IN')}</td>
                                            <td className="px-4 py-3 font-mono-data text-bullish font-medium">{formatPercent(smile.atm_vol)}</td>
                                            <td className={`px-4 py-3 font-mono-data font-medium ${smile.skew >= 0 ? 'text-bullish' : 'text-bearish'}`}>
                                                {formatPercent(smile.skew)}
                                            </td>
                                            <td className="px-4 py-3 font-mono-data text-foreground">{formatPercent(smile.butterfly)}</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </>
            )}
        </div>
    );
}

export default VolatilitySmile;
