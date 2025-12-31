/**
 * Data Context - Manages global data state including the current data date.
 * Provides a refresh function to update the data date after ingestion.
 */

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { getDataInfo } from '../services/api';

const DataContext = createContext(null);

export const DataProvider = ({ children }) => {
    const [dataDate, setDataDate] = useState(null);
    const [isLoading, setIsLoading] = useState(true);

    // Fetch data date from backend
    const refreshDataDate = useCallback(async () => {
        try {
            setIsLoading(true);
            const info = await getDataInfo();
            if (info.has_data && info.data_date) {
                setDataDate(info.data_date);
            } else {
                setDataDate(null);
            }
        } catch (error) {
            console.error('Failed to fetch data info:', error);
        } finally {
            setIsLoading(false);
        }
    }, []);

    // Fetch on mount
    useEffect(() => {
        refreshDataDate();
    }, [refreshDataDate]);

    return (
        <DataContext.Provider value={{ dataDate, refreshDataDate, isLoading }}>
            {children}
        </DataContext.Provider>
    );
};

export const useDataContext = () => {
    const context = useContext(DataContext);
    if (!context) {
        throw new Error('useDataContext must be used within a DataProvider');
    }
    return context;
};

export default DataContext;
