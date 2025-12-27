import { useState, useEffect } from 'react';
import { getCleanOptions, getIVGreeks } from '../services/api';
import { useInstrument } from '../context/InstrumentContext';
import { FileSpreadsheet, RefreshCw, ChevronLeft, ChevronRight } from 'lucide-react';

function OptionChain() {
    const { instrument } = useInstrument();
    const [expiry, setExpiry] = useState(null);
    const [optionType, setOptionType] = useState('all');
    const [loading, setLoading] = useState(true);
    const [data, setData] = useState({ items: [], total: 0 });
    const [page, setPage] = useState(1);
    const [useIV, setUseIV] = useState(true);

    useEffect(() => {
        fetchData();
    }, [instrument, expiry, optionType, page, useIV]);

    const fetchData = async () => {
        setLoading(true);
        try {
            const params = {
                symbol: instrument,
                page,
                page_size: 50,
            };

            if (expiry) params.expiry = expiry;
            if (optionType !== 'all') params.option_type = optionType;

            if (useIV) {
                const result = await getIVGreeks(params);
                setData(result);
            } else {
                const result = await getCleanOptions(params);
                setData(result);
            }
        } catch (err) {
            console.error('Failed to fetch option chain:', err);
            setData({ items: [], total: 0 });
        } finally {
            setLoading(false);
        }
    };

    const formatNumber = (num, decimals = 2) => {
        if (num === null || num === undefined) return '--';
        return num.toFixed(decimals);
    };

    const formatPercent = (num) => {
        if (num === null || num === undefined) return '--';
        return `${(num * 100).toFixed(2)}%`;
    };

    const getIVColor = (iv) => {
        if (!iv) return 'text-muted-foreground';
        if (iv < 0.15) return 'text-bullish';
        if (iv < 0.25) return 'text-primary';
        if (iv < 0.35) return 'text-simulation';
        return 'text-bearish';
    };

    return (
        <div className="space-y-6 animate-fade-in">
            {/* Header */}
            <div>
                <h1 className="text-2xl font-semibold tracking-tight text-foreground flex items-center gap-2">
                    <FileSpreadsheet className="text-primary" />
                    Option Chain
                </h1>
                <p className="text-sm text-muted-foreground">View option prices, IV, and Greeks across strikes and expiries</p>
            </div>

            {/* Controls */}
            <div className="card flex items-center gap-6 p-4">
                <div className="flex items-center gap-2">
                    <label className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold">Type</label>
                    <select
                        value={optionType}
                        onChange={(e) => setOptionType(e.target.value)}
                        className="px-3 py-2 bg-input border border-border rounded-sm text-foreground text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
                        style={{ colorScheme: 'dark' }}
                    >
                        <option value="all">All</option>
                        <option value="CE">Calls</option>
                        <option value="PE">Puts</option>
                    </select>
                </div>

                <div className="flex items-center gap-2">
                    <input
                        type="checkbox"
                        checked={useIV}
                        onChange={(e) => setUseIV(e.target.checked)}
                        className="w-4 h-4 rounded border-border bg-input accent-bullish"
                    />
                    <span className="text-sm text-foreground">Show IV & Greeks</span>
                </div>

                <button
                    onClick={fetchData}
                    className="ml-auto flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground rounded-sm text-sm font-medium hover:bg-primary/90 transition-colors"
                >
                    <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                    Refresh
                </button>
            </div>

            {/* Table */}
            <div className="card p-0 overflow-hidden">
                {loading ? (
                    <div className="flex items-center justify-center h-64">
                        <RefreshCw size={24} className="animate-spin text-primary" />
                    </div>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                            <thead className="bg-secondary border-b border-border">
                                <tr>
                                    <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Strike</th>
                                    <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Type</th>
                                    <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Expiry</th>
                                    {useIV ? (
                                        <>
                                            <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">IV</th>
                                            <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Delta</th>
                                            <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Gamma</th>
                                            <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Vega</th>
                                            <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Theta</th>
                                        </>
                                    ) : (
                                        <>
                                            <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Price</th>
                                            <th className="text-left px-4 py-3 font-semibold text-muted-foreground uppercase text-[10px] tracking-wider">Status</th>
                                        </>
                                    )}
                                </tr>
                            </thead>
                            <tbody>
                                {data.items.length === 0 ? (
                                    <tr>
                                        <td colSpan={useIV ? 8 : 5} className="text-center py-12 text-muted-foreground">
                                            No data available. Run data ingestion first.
                                        </td>
                                    </tr>
                                ) : (
                                    data.items.map((item, idx) => (
                                        <tr key={idx} className="border-b border-border hover:bg-secondary/50 transition-colors">
                                            <td className="px-4 py-3 font-mono-data font-medium text-foreground">{formatNumber(item.strike, 0)}</td>
                                            <td className="px-4 py-3">
                                                <span className={`px-2 py-1 rounded text-xs font-bold ${item.option_type === 'CE' ? 'bg-bullish/10 text-bullish' : 'bg-bearish/10 text-bearish'}`}>
                                                    {item.option_type}
                                                </span>
                                            </td>
                                            <td className="px-4 py-3 font-mono-data text-muted-foreground">{item.expiry}</td>
                                            {useIV ? (
                                                <>
                                                    <td className={`px-4 py-3 font-mono-data font-medium ${getIVColor(item.implied_vol)}`}>
                                                        {formatPercent(item.implied_vol)}
                                                    </td>
                                                    <td className="px-4 py-3 font-mono-data text-foreground">{formatNumber(item.delta, 3)}</td>
                                                    <td className="px-4 py-3 font-mono-data text-foreground">{formatNumber(item.gamma, 5)}</td>
                                                    <td className="px-4 py-3 font-mono-data text-foreground">{formatNumber(item.vega, 2)}</td>
                                                    <td className="px-4 py-3 font-mono-data text-foreground">{formatNumber(item.theta, 2)}</td>
                                                </>
                                            ) : (
                                                <>
                                                    <td className="px-4 py-3 font-mono-data text-foreground">{formatNumber(item.clean_price)}</td>
                                                    <td className="px-4 py-3">
                                                        <span className={`px-2 py-1 rounded text-xs font-bold ${item.is_valid ? 'bg-bullish/10 text-bullish' : 'bg-simulation/10 text-simulation'}`}>
                                                            {item.clean_flag}
                                                        </span>
                                                    </td>
                                                </>
                                            )}
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                )}

                {/* Pagination */}
                {data.total_pages > 1 && (
                    <div className="flex items-center justify-center gap-4 p-4 border-t border-border bg-secondary">
                        <button
                            disabled={page === 1}
                            onClick={() => setPage(p => p - 1)}
                            className="flex items-center gap-1 px-3 py-1.5 rounded-sm text-sm bg-card border border-border hover:bg-secondary disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                        >
                            <ChevronLeft size={14} /> Previous
                        </button>
                        <span className="text-sm text-muted-foreground font-mono">
                            Page {page} of {data.total_pages}
                        </span>
                        <button
                            disabled={page >= data.total_pages}
                            onClick={() => setPage(p => p + 1)}
                            className="flex items-center gap-1 px-3 py-1.5 rounded-sm text-sm bg-card border border-border hover:bg-secondary disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                        >
                            Next <ChevronRight size={14} />
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
}

export default OptionChain;
