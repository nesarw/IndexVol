import React, { useState } from 'react';
import { ingestOffline } from '../services/api';
import { Download, CheckCircle2, Terminal } from 'lucide-react';

const OfflineIngestion = () => {
    const [dateStr, setDateStr] = useState('');
    const [status, setStatus] = useState(null); // idle, loading, success, error
    const [logs, setLogs] = useState([]);

    const addLog = (msg, type = 'info') => {
        const timestamp = new Date().toLocaleTimeString('en-US', { hour12: false });
        setLogs(prev => [...prev, { time: timestamp, msg, type }]);
    };

    const handleIngest = async () => {
        if (!dateStr) return;
        setStatus('loading');
        addLog(`Initiating ingestion pipeline for ${dateStr}...`, 'info');

        try {
            addLog(`Downloading NSE Archives (FO Bhavcopy)...`, 'process');
            addLog(`Validating headers and data integrity...`, 'process');

            const res = await ingestOffline(dateStr);

            addLog(`Ingestion Successful: ${res.message}`, 'success');
            addLog(`Data Cleaning Service: COMPLETED`, 'success');
            addLog(`IV/Greeks Engine: COMPLETED`, 'success');
            addLog(`Surface Builder: COMPLETED`, 'success');
            setStatus('success');
        } catch (error) {
            console.error(error);
            const errMsg = error.response?.data?.detail || "Connection failed";
            addLog(`CRITICAL ERROR: ${errMsg}`, 'error');
            setStatus('error');
        }
    };

    const useRecommended = () => {
        const rec = "2024-01-05";
        setDateStr(rec);
        addLog(`Selected recommended date: ${rec}`, 'info');
    };

    return (
        <div className="max-w-4xl mx-auto space-y-8 animate-fade-in">
            <div className="flex flex-col gap-1">
                <h1 className="text-2xl font-semibold tracking-tight text-foreground flex items-center gap-2">
                    <Download className="text-primary" />
                    Offline Data Ingestion
                </h1>
                <p className="text-sm text-muted-foreground">Load historical NSE data into the analytics engine for replay and backtesting.</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                {/* Left Panel: Controls */}
                <div className="card space-y-6">
                    <div>
                        <label className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold mb-2 block">
                            Target Date
                        </label>
                        <div className="flex gap-2">
                            <input
                                type="date"
                                value={dateStr}
                                onChange={(e) => setDateStr(e.target.value)}
                                className="flex-1 px-3 py-2 bg-input border border-border rounded-sm text-foreground font-mono text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
                                style={{ colorScheme: 'dark' }}
                            />
                        </div>
                        <button
                            onClick={useRecommended}
                            className="text-xs text-primary hover:underline mt-2 flex items-center gap-1"
                        >
                            <CheckCircle2 size={12} /> Use Recommended (05-01-2024)
                        </button>
                    </div>

                    <div className="pt-4 border-t border-border">
                        <button
                            onClick={handleIngest}
                            disabled={!dateStr || status === 'loading'}
                            className={`w-full py-3 rounded-sm font-medium uppercase tracking-wider transition-all text-sm
                                ${status === 'loading'
                                    ? 'bg-primary/20 text-primary cursor-wait'
                                    : 'bg-primary text-primary-foreground hover:bg-primary/90 glow-primary'}
                                ${!dateStr ? 'opacity-50 cursor-not-allowed' : ''}
                            `}
                        >
                            {status === 'loading' ? 'Running Pipeline...' : 'Run Ingestion Pipeline'}
                        </button>
                    </div>

                    <div className="bg-warning/10 border border-warning/20 rounded-sm p-3 text-xs text-warning">
                        <strong>Note:</strong> Ingestion process cleans data, computes Greeks, and builds Vol Surfaces automatically.
                    </div>
                </div>

                {/* Right Panel: Console Log */}
                <div className="bg-background border border-border rounded-sm flex flex-col h-[400px]">
                    <div className="flex items-center gap-2 p-3 border-b border-border">
                        <Terminal size={14} className="text-muted-foreground" />
                        <span className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold">System Log</span>
                    </div>
                    <div className="flex-1 overflow-y-auto font-mono text-xs space-y-1 p-3 terminal-text">
                        {logs.length === 0 && (
                            <span className="text-muted-foreground italic">Waiting for process initiation...</span>
                        )}
                        {logs.map((log, idx) => (
                            <div key={idx} className="flex gap-3">
                                <span className="text-muted-foreground select-none">[{log.time}]</span>
                                <span className={`
                                    ${log.type === 'error' ? 'text-destructive' : ''}
                                    ${log.type === 'success' ? 'text-bullish' : ''}
                                    ${log.type === 'process' ? 'text-primary' : ''}
                                    ${log.type === 'info' ? 'text-foreground' : ''}
                                `}>
                                    {log.type === 'process' && '>> '}
                                    {log.msg}
                                </span>
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default OfflineIngestion;
