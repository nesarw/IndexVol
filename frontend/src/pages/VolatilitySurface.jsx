import React, { useState, useEffect } from 'react';
import Plot from 'react-plotly.js';
import { getVolatilitySurface } from '../services/api';
import { useInstrument } from '../context/InstrumentContext';
import { Globe2, Layers, Grid, RefreshCw } from 'lucide-react';

function VolatilitySurface() {
    const { instrument } = useInstrument();
    const [loading, setLoading] = useState(true);
    const [surfaceData, setSurfaceData] = useState(null);
    const [viewMode, setViewMode] = useState('3d'); // '3d' or 'heatmap'

    useEffect(() => {
        fetchSurfaceData();
    }, [instrument]);

    const fetchSurfaceData = async () => {
        setLoading(true);
        try {
            const data = await getVolatilitySurface(instrument);
            setSurfaceData(data);
        } catch (err) {
            console.error('Failed to fetch surface data:', err);
            setSurfaceData(null);
        } finally {
            setLoading(false);
        }
    };

    // (Helper functions get3DSurfaceData, getHeatmapData kept largely same logic, just styled params)
    const get3DSurfaceData = () => {
        if (!surfaceData) return [];
        const zData = surfaceData.iv_matrix.map(row => row.map(v => v * 100));
        return [{
            z: zData,
            x: surfaceData.strikes,
            y: surfaceData.expiries,
            type: 'surface',
            colorscale: 'Viridis', // More "Quant" feel
            showscale: false, // Cleaner
            contours: {
                z: { show: true, usecolormap: true, highlightcolor: '#fff', project: { z: true } }
            },
            hovertemplate: 'Strike: %{x}<br>DTE: %{y}<br>IV: %{z:.2f}%<extra></extra>',
        }];
    };

    const getHeatmapData = () => {
        if (!surfaceData) return [];
        const zData = surfaceData.iv_matrix.map(row => row.map(v => v * 100));
        return [{
            z: zData,
            x: surfaceData.strikes,
            y: surfaceData.expiries,
            type: 'heatmap',
            colorscale: 'Viridis',
            showscale: true,
        }];
    };

    const formatPercent = (value) => {
        if (value === null || value === undefined) return '--';
        return `${(value * 100).toFixed(2)}%`;
    };

    return (
        <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div className="flex justify-between items-end">
                <div>
                    <h1 className="text-2xl font-semibold tracking-tight text-white flex items-center gap-2">
                        <Globe2 className="text-brand-green" />
                        Volatility Surface
                    </h1>
                    <p className="text-sm text-gray-400">Interactive 3D visualization for <span className="font-mono text-brand-green">{instrument}</span></p>
                </div>

                <div className="flex bg-background-secondary border border-white/10 rounded-sm p-1 gap-1">
                    <button
                        onClick={() => setViewMode('3d')}
                        className={`px-3 py-1 rounded-sm text-xs font-medium flex items-center gap-2 transition-all ${viewMode === '3d' ? 'bg-white/10 text-white' : 'text-gray-400 hover:text-white'}`}
                    >
                        <Layers size={14} /> 3D View
                    </button>
                    <button
                        onClick={() => setViewMode('heatmap')}
                        className={`px-3 py-1 rounded-sm text-xs font-medium flex items-center gap-2 transition-all ${viewMode === 'heatmap' ? 'bg-white/10 text-white' : 'text-gray-400 hover:text-white'}`}
                    >
                        <Grid size={14} /> Heatmap
                    </button>
                    <button
                        onClick={fetchSurfaceData}
                        className="px-3 py-1 text-xs text-brand-green hover:bg-brand-green/10 ml-2 border-l border-white/10"
                    >
                        <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                    </button>
                </div>
            </div>

            {/* Metrics Row */}
            {surfaceData && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <div className="card flex flex-col justify-center items-center py-2 h-20">
                        <span className="text-[10px] uppercase tracking-widest text-gray-500">Spot Price</span>
                        <span className="text-xl font-mono relative top-1">{surfaceData.spot_price?.toLocaleString('en-IN')}</span>
                    </div>
                    <div className="card flex flex-col justify-center items-center py-2 h-20 border-brand-green/20 bg-brand-green/5">
                        <span className="text-[10px] uppercase tracking-widest text-brand-green">ATM Vol</span>
                        <span className="text-xl font-mono text-brand-green relative top-1">{formatPercent(surfaceData.atm_vol)}</span>
                    </div>
                    <div className="card flex flex-col justify-center items-center py-2 h-20">
                        <span className="text-[10px] uppercase tracking-widest text-gray-500">25D Skew</span>
                        <span className="text-xl font-mono relative top-1">{formatPercent(surfaceData.skew_25d)}</span>
                    </div>
                    <div className="card flex flex-col justify-center items-center py-2 h-20">
                        <span className="text-[10px] uppercase tracking-widest text-gray-500">Term Slope</span>
                        <span className="text-xl font-mono relative top-1">{formatPercent(surfaceData.term_slope)}</span>
                    </div>
                </div>
            )}

            {/* Main Plot Area */}
            <div className="card min-h-[500px] flex items-center justify-center relative bg-black/40">
                {loading ? (
                    <div className="text-brand-green animate-pulse flex flex-col items-center gap-2">
                        <Globe2 size={48} className="animate-spin duration-3000" />
                        <span className="text-xs font-mono uppercase tracking-widest">Constructing Surface...</span>
                    </div>
                ) : !surfaceData ? (
                    <div className="text-gray-600 flex flex-col items-center gap-2">
                        <Layers size={48} className="opacity-20" />
                        <span className="text-sm">No surface data found for {instrument}</span>
                        <span className="text-xs text-gray-700">Run Offline Ingestion first</span>
                    </div>
                ) : (
                    <div className="w-full h-[500px]">
                        <Plot
                            data={viewMode === '3d' ? get3DSurfaceData() : getHeatmapData()}
                            layout={{
                                autosize: true,
                                height: 500,
                                margin: { t: 30, r: 20, b: 30, l: 20 },
                                paper_bgcolor: 'transparent',
                                plot_bgcolor: 'transparent',
                                font: { color: '#9ca3af', family: 'Inter' },
                                scene: {
                                    xaxis: { title: 'Strike', gridcolor: '#ffffff10', zerolinecolor: '#ffffff10' },
                                    yaxis: { title: 'Expiry (Days)', gridcolor: '#ffffff10', zerolinecolor: '#ffffff10' },
                                    zaxis: { title: 'IV (%)', gridcolor: '#ffffff10', zerolinecolor: '#ffffff10' },
                                    bgcolor: 'transparent'
                                },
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
                            style={{ width: '100%', height: '100%' }}
                        />
                    </div>
                )}
            </div>
        </div>
    );
}

export default VolatilitySurface;
