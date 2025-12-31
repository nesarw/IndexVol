import React, { useState } from 'react';
import { ingestOffline } from '../services/api';
import { Download, CheckCircle2, Terminal } from 'lucide-react';
import Calendar from '../components/Calendar';
import { useDataContext } from '../context/DataContext';

const OfflineIngestion = () => {
    const [dateStr, setDateStr] = useState('');
    const [status, setStatus] = useState(null); // idle, loading, success, error
    const [logs, setLogs] = useState([]);
    const { refreshDataDate } = useDataContext();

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

            // Refresh the data date in the header
            refreshDataDate();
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

    const handleDateChange = (newDate) => {
        setDateStr(newDate);
        addLog(`Selected target date: ${newDate}`, 'info');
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
                <div className="card h-[400px] flex flex-col justify-between p-3">
                    <div className="space-y-2 flex-1 flex flex-col min-h-0">
                        <label className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold block">
                            Target Date
                        </label>

                        <div className="w-full flex-1 min-h-0 overflow-hidden">
                            <Calendar
                                value={dateStr}
                                onChange={handleDateChange}
                                placeholder="dd - mm - yyyy"
                            />
                        </div>

                        <button
                            onClick={useRecommended}
                            className="text-xs text-primary hover:underline flex items-center gap-1 shrink-0"
                        >
                            <CheckCircle2 size={12} /> Use Recommended (05-01-2024)
                        </button>
                    </div>

                    <div className="space-y-3 mt-3 pt-3 border-t border-border shrink-0">
                        <button
                            onClick={handleIngest}
                            disabled={!dateStr || status === 'loading'}
                            className={`w-full py-2.5 rounded-sm font-medium uppercase tracking-wider transition-all text-xs
                                ${status === 'loading'
                                    ? 'bg-primary/20 text-primary cursor-wait'
                                    : 'bg-primary text-primary-foreground hover:bg-primary/90 glow-primary'}
                                ${!dateStr ? 'opacity-50 cursor-not-allowed' : ''}
                            `}
                        >
                            {status === 'loading' ? 'Running Pipeline...' : 'Run Ingestion Pipeline'}
                        </button>

                        <div className="bg-warning/10 border border-warning/20 rounded-sm p-2 text-[10px] text-warning">
                            <strong>Note:</strong> Ingestion process cleans data, computes Greeks, and builds Vol Surfaces automatically.
                        </div>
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
