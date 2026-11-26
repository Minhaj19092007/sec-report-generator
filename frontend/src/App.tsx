import React from 'react';
import EventReportEditor from './components/EventReportEditor';

function App() {
  return (
    <div className="min-h-screen bg-gray-100 flex flex-col justify-between">
      {/* Top-level modern single-page navigation header */}
      <nav className="bg-slate-950 px-6 py-3.5 flex items-center justify-between border-b border-slate-800 shadow-lg sticky top-0 z-40 backdrop-blur-md">
        <div className="flex items-center gap-3.5">
          <div className="w-12 h-12 rounded-xl bg-white p-1 flex items-center justify-center shadow-lg shadow-teal-500/20 border border-slate-700/60 overflow-hidden shrink-0">
            <img src="/idealab_logo.png" alt="Idea Lab Logo" className="w-full h-full object-contain" />
          </div>
          <div>
            <span className="text-2xl font-extrabold tracking-tight bg-gradient-to-r from-white via-slate-100 to-teal-300 bg-clip-text text-transparent drop-shadow-sm">
              SEC Report Generator
            </span>
            <p className="text-[11px] text-teal-400/80 font-medium tracking-wide">
              Event Documentation Platform
            </p>
          </div>
        </div>
      </nav>

      {/* Main Unified Content Area */}
      <main className="flex-1">
        <EventReportEditor />
      </main>

      {/* Modern Sleek Footer */}
      <footer className="bg-slate-950 border-t border-slate-800/90 text-slate-400 py-6 px-6 shadow-2xl mt-12">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4 text-xs">
          {/* Left: Branding & Tagline */}
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-white p-0.5 flex items-center justify-center shadow-md border border-slate-700 overflow-hidden shrink-0">
              <img src="/idealab_logo.png" alt="Idea Lab Logo" className="w-full h-full object-contain" />
            </div>
            <div>
              <span className="font-bold text-slate-200 tracking-tight text-sm">
                SEC Report Generator
              </span>
              <p className="text-[11px] text-slate-500">
                Institutional Event Documentation Platform
              </p>
            </div>
          </div>

          {/* Center: Creator Credit with Badges */}
          <div className="flex flex-col sm:flex-row items-center gap-2.5 text-center sm:text-left">
            <span className="text-slate-400 text-xs">
              Developed by{' '}
              <span className="font-bold text-sm bg-gradient-to-r from-teal-300 via-emerald-300 to-cyan-300 bg-clip-text text-transparent">
                Minhaj Ahamed
              </span>
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-semibold bg-teal-500/10 text-teal-300 border border-teal-500/30 shadow-xs">
              <span className="w-1.5 h-1.5 rounded-full bg-teal-400 animate-pulse"></span>
              Idea Lab Coordinator
            </span>
          </div>

          {/* Right: Copyright & Status */}
          <div className="flex items-center gap-3 text-[11px] text-slate-500">
            <span>© {new Date().getFullYear()} All rights reserved</span>
            <span>•</span>
            <span className="flex items-center gap-1.5 text-slate-400">
              <span className="w-2 h-2 rounded-full bg-emerald-500 shadow-sm shadow-emerald-500/50"></span>
              Live &amp; Protected
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default App;
