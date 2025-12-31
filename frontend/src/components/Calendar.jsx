import React, { useState, useEffect } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

const Calendar = ({ value, onChange }) => {
    const [currentDate, setCurrentDate] = useState(new Date());

    // Initialize/Update internal date from value prop
    useEffect(() => {
        if (value) {
            const date = new Date(value);
            if (!isNaN(date.getTime())) {
                setCurrentDate(date);
            }
        }
    }, [value]);

    const months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ];

    const getDaysInMonth = (year, month) => {
        return new Date(year, month + 1, 0).getDate();
    };

    const getFirstDayOfMonth = (year, month) => {
        return new Date(year, month, 1).getDay();
    };

    const handlePrevMonth = () => {
        setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1));
    };

    const handleNextMonth = () => {
        setCurrentDate(new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1));
    };

    const handleDateClick = (day) => {
        const year = currentDate.getFullYear();
        const month = currentDate.getMonth(); // 0-indexed
        const newDate = new Date(year, month, day);

        // Format as YYYY-MM-DD using local time to avoid UTC shifts
        const y = year;
        const m = String(month + 1).padStart(2, '0');
        const d = String(day).padStart(2, '0');
        const formattedDate = `${y}-${m}-${d}`;

        onChange(formattedDate);
        setCurrentDate(newDate); // Update internal view to selected date
    };

    const renderCalendarDays = () => {
        const year = currentDate.getFullYear();
        const month = currentDate.getMonth();

        const daysInMonth = getDaysInMonth(year, month);
        const firstDay = getFirstDayOfMonth(year, month);
        const daysInPrevMonth = getDaysInMonth(year, month - 1); // Handles year wrap automatically

        const days = [];

        // Previous month days
        for (let i = firstDay - 1; i >= 0; i--) {
            days.push(
                <div key={`prev-${i}`} className="w-6 h-6" />
            );
        }

        // Current month days
        for (let i = 1; i <= daysInMonth; i++) {
            // Construct date string manually in local time to match value prop
            const m = String(month + 1).padStart(2, '0');
            const d = String(i).padStart(2, '0');
            const dateStr = `${year}-${m}-${d}`;

            const isSelected = value === dateStr;

            days.push(
                <button
                    key={`curr-${i}`}
                    onClick={() => handleDateClick(i)}
                    className={`
                        text-[10px] font-medium rounded-full w-6 h-6 flex items-center justify-center mx-auto transition-all
                        ${isSelected
                            ? 'bg-accent text-accent-foreground shadow-glow-accent'
                            : 'text-foreground hover:bg-white/10'}
                    `}
                >
                    {i}
                </button>
            );
        }

        // Next month days (fill remaining grid slots)
        const totalSlots = 42; // 6 rows * 7 columns
        const remainingSlots = totalSlots - days.length;

        for (let i = 1; i <= remainingSlots; i++) {
            days.push(
                <div key={`next-${i}`} className="w-6 h-6" />
            );
        }

        return days;
    };

    return (
        <div className="font-mono w-full h-full flex flex-col">
            <div className="
                w-full px-2 py-1 flex-1 flex flex-col
                bg-[#161618]/90 backdrop-blur-xl
                border border-white/10 rounded-xl overflow-hidden
                shadow-2xl animate-fade-in
                bg-gradient-to-br from-[#1e1e24] to-[#161618]
            ">
                {/* Header */}
                <div className="flex items-center justify-between mb-1 text-foreground shrink-0 pt-1">
                    <button onClick={handlePrevMonth} className="p-0.5 hover:bg-white/5 rounded-full transition-colors">
                        <ChevronLeft size={14} />
                    </button>
                    <span className="font-semibold text-xs tracking-wide">
                        {months[currentDate.getMonth()]} {currentDate.getFullYear()}
                    </span>
                    <button onClick={handleNextMonth} className="p-0.5 hover:bg-white/5 rounded-full transition-colors">
                        <ChevronRight size={14} />
                    </button>
                </div>

                {/* Days Header */}
                <div className="grid grid-cols-7 mb-1 shrink-0">
                    {['S', 'M', 'T', 'W', 'T', 'F', 'S'].map((day, idx) => (
                        <div key={idx} className="text-center text-[9px] font-bold text-muted-foreground/60 tracking-widest">
                            {day}
                        </div>
                    ))}
                </div>

                {/* Days Grid */}
                <div className="grid grid-cols-7 gap-y-0.5 flex-1">
                    {renderCalendarDays()}
                </div>
            </div>
        </div>
    );
};

export default Calendar;
