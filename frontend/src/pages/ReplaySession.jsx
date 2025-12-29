import React, { useState, useEffect, useRef } from 'react';
import { startReplay, stopReplay } from '../services/api';
import { Play, Square, Terminal, Activity } from 'lucide-react';
import { useInstrument } from '../context/InstrumentContext';

const ReplaySession = () => {
    const { instrument } = useInstrument();
    const [date, setDate] = useState('2024-01-05');
    const [speed, setSpeed] = useState(1.0);
    const [isPlaying, setIsPlaying] = useState(false);
    const [ticks, setTicks] = useState([]);
    const ws = useRef(null);
    const ticksEndRef = useRef(null);

    // Auto-scroll to bottom of log
    const scrollToBottom = () => {
        ticksEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    useEffect(() => {
        scrollToBottom();
    }, [ticks]);

    // WebSocket connection
    useEffect(() => {
        const wsUrl = `ws://${window.location.hostname}:8000/ws`;
        ws.current = new WebSocket(wsUrl);

        ws.current.onopen = () => {
            console.log("Connected to Replay WebSocket");
        };

        ws.current.onmessage = (event) => {
            const data = JSON.parse(event.data);
            setTicks(prev => [...prev.slice(-99), data]);

            if (data.type === 'status' && data.message === 'Replay finished') {
                setIsPlaying(false);
            }
        };

        return () => {
            if (ws.current) {
                ws.current.close();
            }
        };
    }, []);

    const handleStart = async (e) => {
        e.preventDefault();
        try {
            await startReplay(date, speed);
            setIsPlaying(true);
            setTicks([]);
        } catch (err) {
            console.error("Failed to start replay:", err);
        }
    };

    const handleStop = async () => {
        try {
            await stopReplay();
            setIsPlaying(false);
        } catch (err) {
            console.error("Failed to stop replay:", err);
        }
    };

    return (
        <div className="space-y-6 animate-fade-in">
            {/* Header */}
            <div>
                <h1 className="text-2xl font-semibold tracking-tight text-foreground flex items-center gap-2">
                    <Activity className="text-simulation" />
                    Market Replay Simulator
                </h1>
                <p className="text-sm text-muted-foreground">Replay historical market data for <span className="font-mono text-primary">{instrument}</span> as if it were live.</p>
            </div>

            {/* Controls Bar */}
            <div className="card flex flex-wrap items-center gap-6 p-4">
                <div className="flex flex-col gap-1 min-w-[180px]">
                    <label className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold">Replay Date</label>
                    <input
                        type="date"
                        value={date}
                        onChange={(e) => setDate(e.target.value)}
                        disabled={isPlaying}
                        className="px-3 py-2 bg-input border border-border rounded-sm text-foreground font-mono text-sm focus:outline-none focus:ring-2 focus:ring-primary/50"
                        style={{ colorScheme: 'dark' }}
                    />
                </div>

                <div className="flex flex-col gap-1 min-w-[150px]">
                    <label className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold">Speed</label>
                    <div className="flex items-center gap-3">
                        <input
                            type="range"
                            min="0.5" max="10" step="0.5"
                            value={speed}
                            onChange={(e) => setSpeed(parseFloat(e.target.value))}
                            disabled={isPlaying}
                            className="h-2 w-28 rounded-lg appearance-none cursor-pointer bg-secondary"
                            style={{ accentColor: 'hsl(38 92% 50%)' }}
                        />
                        <span className="font-mono text-sm text-simulation font-medium min-w-[40px]">{speed.toFixed(1)}x</span>
                    </div>
                </div>

                <div className="h-8 w-px bg-border mx-2"></div>

                <div className="flex items-center gap-3">
                    {!isPlaying ? (
                        <button
                            onClick={handleStart}
                            disabled={!date}
                            className="flex items-center gap-2 px-6 py-2.5 rounded-sm font-medium uppercase tracking-wider text-sm bg-primary text-primary-foreground hover:bg-primary/90 glow-primary transition-all"
                        >
                            <Play size={16} fill="currentColor" /> START
                        </button>
                    ) : (
                        <button
                            onClick={handleStop}
                            className="flex items-center gap-2 px-6 py-2.5 rounded-sm font-medium uppercase tracking-wider text-sm bg-destructive text-destructive-foreground hover:bg-destructive/90 glow-destructive transition-all"
                        >
                            <Square size={16} fill="currentColor" /> STOP
                        </button>
                    )}
                </div>
            </div>

            {/* Live Feed Terminal */}
            <div className="bg-card border border-accent/30 rounded-sm h-[calc(100vh-320px)] flex flex-col overflow-hidden">
                <div className="bg-secondary p-3 border-b border-border flex justify-between items-center">
                    <div className="flex items-center gap-2">
                        <Terminal size={14} className="text-simulation" />
                        <span className="text-[10px] uppercase tracking-widest text-muted-foreground font-semibold">Live Tick Feed</span>
                    </div>
                    {isPlaying && (
                        <span className="flex items-center gap-2 px-2 py-0.5 rounded bg-simulation/10 text-simulation text-[10px] font-mono animate-pulse">
                            <span className="w-1.5 h-1.5 rounded-full bg-simulation animate-beat"></span>
                            Receiving Data
                        </span>
                    )}
                </div>

                <div className="flex-1 overflow-y-auto p-4 font-mono text-xs space-y-1 bg-background">
                    {ticks.length === 0 && (
                        <div className="h-full flex flex-col items-center justify-center text-muted-foreground space-y-2">
                            <Activity size={32} className="opacity-30" />
                            <span>No active data stream</span>
                        </div>
                    )}
                    {ticks.map((tick, index) => {
                        const time = tick.timestamp ? new Date(tick.timestamp).toLocaleTimeString() : 'TIME';
                        const type = tick.type ? tick.type.toUpperCase() : 'INFO';

                        return (
                            <div key={index} className="flex gap-4 border-l-2 border-transparent hover:border-primary/30 pl-2 py-0.5 hover:bg-secondary/50 transition-colors">
                                <span className="text-muted-foreground w-20 shrink-0 select-none">[{time}]</span>
                                <span className={`
                                    w-16 shrink-0 font-bold
                                    ${type === 'TRADE' ? 'text-bullish' : 'text-primary'}
                                `}>{type}</span>
                                <span className="text-foreground">
                                    {tick.message || JSON.stringify(tick)}
                                </span>
                            </div>
                        );
                    })}
                    <div ref={ticksEndRef} />
                </div>
            </div>
        </div>
    );
};

export default ReplaySession;
