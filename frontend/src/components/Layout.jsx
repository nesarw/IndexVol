import React, { useState, useEffect } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
    LayoutDashboard,
    FileSpreadsheet,
    TrendingUp,
    Globe2,
    AlertTriangle,
    Download,
    Rewind,
    Menu,
    ChevronDown,
    Activity
} from 'lucide-react';
import { useInstrument } from '../context/InstrumentContext';

const SidebarItem = ({ to, icon: Icon, label, onClick }) => {
    return (
        <NavLink
            to={to}
            onClick={onClick}
            className={({ isActive }) => `
        flex items-center gap-3 px-4 py-2 text-sm font-medium transition-colors
        border-l-2
        ${isActive
                    ? 'border-primary text-primary bg-primary/5'
                    : 'border-transparent text-muted-foreground hover:text-foreground hover:bg-secondary'}
      `}
        >
            <Icon size={18} />
            <span>{label}</span>
        </NavLink>
    );
};

const Layout = () => {
    const { instrument, setInstrument } = useInstrument();
    const location = useLocation();
    const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
    const [isDropdownOpen, setIsDropdownOpen] = useState(false);

    // Live replay status
    const [isLive, setIsLive] = useState(false);

    // Current date - use today's date as default
    const today = new Date().toISOString().split('T')[0];
    const [currentDate, setCurrentDate] = useState(today);

    // Check if we are in replay mode
    useEffect(() => {
        if (location.pathname === '/replay') setIsLive(true);
        else setIsLive(false);
    }, [location]);

    const handleInstrumentSelect = (inst) => {
        setInstrument(inst);
        setIsDropdownOpen(false);
    };

    return (
        <div className="flex min-h-screen h-full w-full bg-background text-foreground font-sans overflow-hidden">
            {/* Sidebar */}
            <aside className={`
                fixed inset-y-0 left-0 z-50 w-64 bg-sidebar border-r border-sidebar-border transform transition-transform duration-200 ease-in-out
                md:relative md:translate-x-0
                ${isMobileMenuOpen ? 'translate-x-0' : '-translate-x-full'}
            `}>
                <div className="h-16 flex items-center px-6 border-b border-sidebar-border">
                    <span className="font-mono text-2xl font-bold tracking-tight text-foreground">
                        Index<span className="text-primary">Vol</span>
                    </span>
                </div>

                <div className="py-6 flex flex-col gap-1 overflow-y-auto h-[calc(100vh-4rem)]">
                    <div className="px-4 mb-2 text-xs font-mono text-muted-foreground uppercase tracking-widest">Analytics</div>
                    <SidebarItem to="/" icon={LayoutDashboard} label="Dashboard" onClick={() => setIsMobileMenuOpen(false)} />
                    <SidebarItem to="/option-chain" icon={FileSpreadsheet} label="Option Chain" onClick={() => setIsMobileMenuOpen(false)} />
                    <SidebarItem to="/smile" icon={TrendingUp} label="Volatility Smile" onClick={() => setIsMobileMenuOpen(false)} />
                    <SidebarItem to="/surface" icon={Globe2} label="Vol Surface 3D" onClick={() => setIsMobileMenuOpen(false)} />
                    <SidebarItem to="/risk" icon={AlertTriangle} label="Risk Analytics" onClick={() => setIsMobileMenuOpen(false)} />

                    <div className="border-t border-sidebar-border my-4 mx-4"></div>

                    <div className="px-4 mb-2 text-xs font-mono text-muted-foreground uppercase tracking-widest">System</div>
                    <SidebarItem to="/ingest" icon={Download} label="Offline Ingestion" onClick={() => setIsMobileMenuOpen(false)} />
                    <SidebarItem to="/replay" icon={Rewind} label="Market Replay" onClick={() => setIsMobileMenuOpen(false)} />
                </div>
            </aside>

            {/* Main Content */}
            <main className="flex-1 flex flex-col min-w-0 bg-background">
                {/* Top Bar */}
                <header className="h-16 flex items-center justify-between px-6 bg-card border-b border-border z-40 sticky top-0">
                    <div className="flex items-center gap-4">
                        <button
                            className="md:hidden text-muted-foreground hover:text-foreground"
                            onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
                        >
                            <Menu size={24} />
                        </button>

                        {/* Instrument Selector - Fixed dropdown */}
                        <div className="relative">
                            <button
                                onClick={() => setIsDropdownOpen(!isDropdownOpen)}
                                className="flex items-center gap-2 font-mono text-lg font-bold hover:text-primary transition-colors px-3 py-2 rounded-sm bg-secondary border border-border"
                            >
                                {instrument}
                                <ChevronDown size={16} className="text-muted-foreground" />
                            </button>

                            {/* Dropdown menu - click-based, fully opaque */}
                            {isDropdownOpen && (
                                <div className="absolute top-full left-0 mt-2 w-48 bg-card border border-border rounded-sm shadow-xl z-50">
                                    {['NIFTY', 'BANKNIFTY'].map(inst => (
                                        <button
                                            key={inst}
                                            onClick={() => handleInstrumentSelect(inst)}
                                            className={`w-full text-left px-4 py-3 text-sm font-mono hover:bg-secondary transition-colors ${instrument === inst ? 'text-primary bg-primary/10' : 'text-foreground'}`}
                                        >
                                            {inst}
                                        </button>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    <div className="flex items-center gap-6">
                        {/* Date Display */}
                        <div className="hidden md:flex flex-col items-end">
                            <span className="text-[10px] text-muted-foreground uppercase tracking-wider font-medium">Market Date</span>
                            <span className="font-mono text-sm text-foreground">{currentDate}</span>
                        </div>

                        {/* Status Indicator */}
                        <div className="flex items-center gap-2 px-3 py-1.5 bg-secondary rounded-full border border-border">
                            <div className={`w-2 h-2 rounded-full ${isLive ? 'bg-primary animate-pulse' : 'bg-muted-foreground'}`}></div>
                            <span className="text-xs font-medium tracking-wide text-foreground">
                                {isLive ? 'LIVE REPLAY' : 'OFFLINE MODE'}
                            </span>
                        </div>
                    </div>
                </header>

                {/* Click outside to close dropdown */}
                {isDropdownOpen && (
                    <div
                        className="fixed inset-0 z-30"
                        onClick={() => setIsDropdownOpen(false)}
                    />
                )}

                {/* Page Content */}
                <div className="flex-1 overflow-y-auto p-6 scroll-smooth">
                    <div className="max-w-7xl mx-auto">
                        <Outlet />
                    </div>
                </div>
            </main>
        </div>
    );
};

export default Layout;
