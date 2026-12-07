"use client";

import React, { useState } from "react";
import { Sidebar } from "./Sidebar";
import { SettingsModal } from "./SettingsModal";
import { Menu } from "lucide-react";

export const AppLayout = ({ 
  children,
}: { 
  children: React.ReactNode;
}) => {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  return (
    <div className="flex h-screen bg-background overflow-hidden selection:bg-primary/20">
      <Sidebar isOpen={isSidebarOpen} setIsOpen={setIsSidebarOpen} />
      <SettingsModal />
      
      <main className="flex-1 flex flex-col min-w-0 h-full overflow-hidden relative">
        {/* Mobile Header (only visible on small screens) */}
        <header className="h-14 shrink-0 flex items-center px-4 border-b border-border bg-background lg:hidden z-10">
          <button 
            type="button"
            onClick={() => setIsSidebarOpen(true)}
            aria-label="Open navigation sidebar"
            className="p-2 -ml-2 text-muted-foreground hover:text-foreground hover:bg-muted rounded-full transition-colors cursor-pointer"
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="ml-2 font-medium text-foreground">PCF Calculator</span>
        </header>

        {/* Content Area - fully bleeds in chat UI */}
        <div className="flex-1 overflow-hidden relative flex">
          {children}
        </div>
      </main>
    </div>
  );
};
