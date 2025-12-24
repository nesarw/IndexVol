import React, { createContext, useContext, useState } from 'react';

const InstrumentContext = createContext();

export function InstrumentProvider({ children }) {
    const [instrument, setInstrument] = useState('NIFTY');

    return (
        <InstrumentContext.Provider value={{ instrument, setInstrument }}>
            {children}
        </InstrumentContext.Provider>
    );
}

export function useInstrument() {
    const context = useContext(InstrumentContext);
    if (!context) {
        throw new Error('useInstrument must be used within an InstrumentProvider');
    }
    return context;
}
