import React, { useState, useMemo } from 'react';
import { StepUpload } from './StepUpload';
import { StepChecklist } from './StepChecklist';
import { StepReplacementForm } from './StepReplacementForm';
import { StepPreviewExport } from './StepPreviewExport';
import { ChangeReviewModal } from './ChangeReviewModal';
import type {
  AnalysisResponse,
  ElementModification,
  ModificationResponse,
} from '../types';
import { modifyDocument } from '../services/api';

const STEPS = ['Upload & Analyze', 'Select & Replace', 'Preview & Export'];

export default function EventReportMode() {
  const [step, setStep] = useState<number>(0);
  const [subStep2, setSubStep2] = useState<'checklist' | 'form'>('checklist');
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [modifications, setModifications] = useState<Record<string, ElementModification>>({});
  const [showReviewModal, setShowReviewModal] = useState<boolean>(false);
  const [isApplyingModifications, setIsApplyingModifications] = useState<boolean>(false);
  const [modificationResult, setModificationResult] = useState<ModificationResponse | null>(null);

  const docName = analysis?.filename || '';

  const allElements = useMemo(() => {
    if (!analysis) return [];
    return [...analysis.elements, ...(analysis.unclassified_elements || [])];
  }, [analysis]);

  const reset = () => {
    setStep(0);
    setSubStep2('checklist');
    setAnalysis(null);
    setSelectedIds([]);
    setModifications({});
    setModificationResult(null);
    setShowReviewModal(false);
  };

  const handleAnalysisComplete = (newAnalysis: AnalysisResponse) => {
    setAnalysis(newAnalysis);
    setSelectedIds([]);
    setModifications({});
    setModificationResult(null);
    setStep(1);
    setSubStep2('checklist');
  };

  const handleToggleElement = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSelectCategory = (category: string, selectAll: boolean) => {
    if (!analysis) return;
    const catElemIds = allElements
      .filter((e) => e.category === category && e.is_editable)
      .map((e) => e.id);

    setSelectedIds((prev) => {
      const set = new Set(prev);
      catElemIds.forEach((id) => {
        if (selectAll) set.add(id);
        else set.delete(id);
      });
      return Array.from(set);
    });
  };

  const handleSelectAll = () => {
    if (!analysis) return;
    const allEditableIds = allElements.filter((e) => e.is_editable).map((e) => e.id);
    setSelectedIds(allEditableIds);
  };

  const handleDeselectAll = () => {
    setSelectedIds([]);
  };

  const handleContinueToForm = () => {
    if (selectedIds.length === 0) return;
    setSubStep2('form');
  };

  const handleContinueToReview = (updatedMods: ElementModification[]) => {
    const map: Record<string, ElementModification> = {};
    for (const m of updatedMods) {
      map[m.element_id] = m;
    }
    setModifications(map);
    setShowReviewModal(true);
  };

  const handleConfirmModifications = async () => {
    if (!analysis) return;
    setIsApplyingModifications(true);
    try {
      const activeMods = selectedIds.map((id) => modifications[id]).filter(Boolean);
      const res = await modifyDocument(analysis.document_id, activeMods);
      setModificationResult(res);
      setShowReviewModal(false);
      setStep(2);
    } catch (err: any) {
      alert(`Error applying modifications: ${err.message || 'Unknown error'}`);
    } finally {
      setIsApplyingModifications(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-100 flex flex-col">
      {/* Original dark wizard header */}
      <header className="bg-slate-900 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <div>
            <h1 className="text-white font-bold text-lg leading-tight">Event Report Editor</h1>
            <p className="text-slate-400 text-xs">AI-Assisted Report Analysis &amp; Selective Modification</p>
          </div>
          <span className="bg-teal-600 text-white text-xs font-semibold px-3 py-1 rounded-lg">Saveetha SEC</span>
        </div>
        {/* Step indicator */}
        <div className="flex items-center gap-2">
          {STEPS.map((label, i) => (
            <React.Fragment key={label}>
              {i > 0 && <span className="w-8 h-px bg-slate-600" />}
              <div className={`flex items-center gap-2 px-4 py-2 rounded-lg ${
                i === step ? 'bg-teal-500 text-slate-900 font-semibold'
                : i < step ? 'bg-teal-900/40 text-teal-300'
                : 'text-slate-500'}`}>
                <span className="text-xs font-bold">{i + 1}</span>
                <span className="text-sm">{label}</span>
              </div>
            </React.Fragment>
          ))}
        </div>
        <div className="flex items-center gap-3">
          {docName && (
            <span className="bg-slate-800 text-teal-300 text-xs px-3 py-2 rounded-lg max-w-[260px] truncate">
              {docName}
            </span>
          )}
          <button onClick={reset}
            className="bg-slate-800 hover:bg-slate-700 text-white text-sm px-4 py-2 rounded-lg transition">
            New Document
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {step === 0 && (
          <StepUpload onAnalysisComplete={handleAnalysisComplete} />
        )}

        {step === 1 && analysis && subStep2 === 'checklist' && (
          <StepChecklist
            analysis={analysis}
            selectedIds={selectedIds}
            onToggleElement={handleToggleElement}
            onSelectCategory={handleSelectCategory}
            onSelectAll={handleSelectAll}
            onDeselectAll={handleDeselectAll}
            onContinue={handleContinueToForm}
          />
        )}

        {step === 1 && analysis && subStep2 === 'form' && (
          <StepReplacementForm
            analysis={analysis}
            selectedIds={selectedIds}
            initialModifications={modifications}
            onBack={() => setSubStep2('checklist')}
            onContinueToReview={handleContinueToReview}
          />
        )}

        {step === 2 && analysis && modificationResult && (
          <StepPreviewExport
            analysis={analysis}
            modResult={modificationResult}
            onModifyMore={() => {
              setStep(1);
              setSubStep2('checklist');
            }}
            onReset={reset}
          />
        )}
      </main>

      {/* REVIEW MODAL */}
      {showReviewModal && analysis && (
        <ChangeReviewModal
          elements={allElements}
          modifications={selectedIds.map((id) => modifications[id]).filter(Boolean)}
          onConfirm={handleConfirmModifications}
          onEditItem={() => {
            setShowReviewModal(false);
            setSubStep2('form');
          }}
          onRemoveItem={(elemId) => {
            setSelectedIds((prev) => prev.filter((id) => id !== elemId));
            setModifications((prev) => {
              const copy = { ...prev };
              delete copy[elemId];
              return copy;
            });
          }}
          onClose={() => setShowReviewModal(false)}
          isApplying={isApplyingModifications}
        />
      )}
    </div>
  );
}
