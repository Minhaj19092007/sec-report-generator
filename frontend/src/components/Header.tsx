import React from 'react';
import { FileText, CheckCircle2, RefreshCw, Sparkles, Layers } from 'lucide-react';

interface HeaderProps {
  currentStep: number;
  onStepClick: (step: number) => void;
  documentName?: string;
  onReset: () => void;
  appMode?: 'universal' | 'event_report' | 'pdf';
  onModeChange?: (mode: 'universal' | 'event_report' | 'pdf') => void;
}

export const Header: React.FC<HeaderProps> = ({
  currentStep,
  onStepClick,
  documentName,
  onReset,
  appMode = 'universal',
  onModeChange,
}) => {
  const steps = [
    { number: 1, label: 'Upload & Analyze' },
    { number: 2, label: 'Select & Replace' },
    { number: 3, label: 'Preview & Export' },
  ];

  return (
    <header className="bg-slate-900 text-white shadow-md border-b border-slate-800 sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo & Mode Selection */}
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-purple-500/20 border border-purple-500/40 flex items-center justify-center text-purple-400">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-extrabold text-base tracking-tight text-white">
                    SEC Report Generator
                  </span>
                </div>
                <p className="text-[10px] text-slate-400 hidden sm:block">
                  Universal Document Automation Platform
                </p>
              </div>
            </div>

            {/* Platform Mode Switcher */}
            {onModeChange && (
              <div className="hidden sm:flex bg-slate-800/90 p-1 rounded-xl border border-slate-700/60 text-xs">
                <button
                  onClick={() => onModeChange('universal')}
                  className={`px-3 py-1 rounded-lg font-semibold flex items-center gap-1.5 transition-all ${
                    appMode === 'universal'
                      ? 'bg-purple-600 text-white shadow-xs'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Layers className="w-3.5 h-3.5" />
                  Universal Platform
                </button>
                <button
                  onClick={() => onModeChange('event_report')}
                  className={`px-3 py-1 rounded-lg font-semibold flex items-center gap-1.5 transition-all ${
                    appMode === 'event_report'
                      ? 'bg-teal-600 text-white shadow-xs'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <FileText className="w-3.5 h-3.5" />
                  Event Report Mode
                </button>
                <button
                  onClick={() => onModeChange('pdf')}
                  className={`px-3 py-1 rounded-lg font-semibold flex items-center gap-1.5 transition-all ${
                    appMode === 'pdf'
                      ? 'bg-indigo-600 text-white shadow-xs'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <FileText className="w-3.5 h-3.5" />
                  PDF Automation
                </button>
              </div>
            )}
          </div>

          {/* Stepper only for legacy event report mode */}
          {appMode === 'event_report' && (
            <div className="hidden md:flex items-center space-x-2">
              {steps.map((step, idx) => {
                const isActive = currentStep === step.number;
                const isPast = currentStep > step.number;

                return (
                  <React.Fragment key={step.number}>
                    <button
                      onClick={() => {
                        if (isPast) onStepClick(step.number);
                      }}
                      disabled={!isPast && !isActive}
                      className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium transition-all ${
                        isActive
                          ? 'bg-teal-500 text-slate-950 font-semibold shadow-sm'
                          : isPast
                          ? 'text-teal-300 hover:bg-slate-800 cursor-pointer'
                          : 'text-slate-500 cursor-not-allowed'
                      }`}
                    >
                      <span
                        className={`w-5 h-5 rounded-full flex items-center justify-center text-xs font-bold ${
                          isActive
                            ? 'bg-slate-950 text-teal-400'
                            : isPast
                            ? 'bg-teal-500/20 text-teal-300'
                            : 'bg-slate-800 text-slate-500'
                        }`}
                      >
                        {isPast ? <CheckCircle2 className="w-3.5 h-3.5" /> : step.number}
                      </span>
                      <span>{step.label}</span>
                    </button>
                    {idx < steps.length - 1 && (
                      <div
                        className={`w-8 h-0.5 transition-colors ${
                          isPast ? 'bg-teal-500/60' : 'bg-slate-800'
                        }`}
                      />
                    )}
                  </React.Fragment>
                );
              })}
            </div>
          )}

          {/* Active File / Reset Action */}
          <div className="flex items-center gap-3">
            {documentName && (
              <div className="hidden lg:flex items-center gap-2 bg-slate-800/80 px-3 py-1 rounded-lg border border-slate-700/60 text-xs text-slate-300 max-w-xs truncate">
                <span className="w-2 h-2 rounded-full bg-purple-400 animate-pulse" />
                <span className="truncate" title={documentName}>
                  {documentName}
                </span>
              </div>
            )}
            {documentName && (
              <button
                onClick={onReset}
                className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white bg-slate-800 hover:bg-slate-700 px-2.5 py-1.5 rounded-lg border border-slate-700 transition-colors"
                title="Start with a new document"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">New Document</span>
              </button>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
