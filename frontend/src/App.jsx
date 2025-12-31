import React, { useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { InstrumentProvider } from './context/InstrumentContext';
import { DataProvider } from './context/DataContext';
import Layout from './components/Layout';

// Page Imports - Using actual components, not placeholders
import Dashboard from './pages/Dashboard';
import OfflineIngestion from './pages/OfflineIngestion';
import ReplaySession from './pages/ReplaySession';
import VolatilitySurface from './pages/VolatilitySurface';
import OptionChain from './pages/OptionChain';
import VolatilitySmile from './pages/VolatilitySmile';
import RiskAnalytics from './pages/RiskAnalytics';

function App() {
    return (
        <InstrumentProvider>
            <DataProvider>
                <BrowserRouter>
                    <Routes>
                        <Route element={<Layout />}>
                            <Route path="/" element={<Dashboard />} />
                            <Route path="/option-chain" element={<OptionChain />} />
                            <Route path="/smile" element={<VolatilitySmile />} />
                            <Route path="/surface" element={<VolatilitySurface />} />
                            <Route path="/risk" element={<RiskAnalytics />} />

                            <Route path="/ingest" element={<OfflineIngestion />} />
                            <Route path="/replay" element={<ReplaySession />} />

                            <Route path="*" element={<Navigate to="/" replace />} />
                        </Route>
                    </Routes>
                </BrowserRouter>
            </DataProvider>
        </InstrumentProvider>
    );
}

export default App;
