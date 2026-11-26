import React, { useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Upload,
  RefreshCw,
  Image as ImageIcon,
  AlertTriangle,
  Link as LinkIcon,
} from 'lucide-react';
import type { AnalysisResponse, ElementModification } from '../types';
import { TableEditor } from './TableEditor';
import { PhotoGalleryEditor } from './PhotoGalleryEditor';
import { SDGEditor } from './SDGEditor';
import { uploadImage } from '../services/api';

interface StepReplacementFormProps {
  analysis: AnalysisResponse;
  selectedIds: string[];
  initialModifications: Record<string, ElementModification>;
  onBack: () => void;
  onContinueToReview: (modifications: ElementModification[]) => void;
}

export const StepReplacementForm: React.FC<StepReplacementFormProps> = ({
  analysis,
  selectedIds,
  initialModifications,
  onBack,
  onContinueToReview,
}) => {
  const allElements = [
    ...analysis.elements,
    ...(analysis.unclassified_elements || []),
  ];
  const selectedElements = allElements.filter((e) => selectedIds.includes(e.id));

  // State mapping element_id -> ElementModification
  const [mods, setMods] = useState<Record<string, ElementModification>>(() => {
    const map: Record<string, ElementModification> = {};
    for (const elem of selectedElements) {
      if (initialModifications[elem.id]) {
        map[elem.id] = initialModifications[elem.id];
      } else {
        // Initialize default modification based on type
        map[elem.id] = {
          element_id: elem.id,
          replacement_type: elem.replacement_type,
          text_value:
            elem.replacement_type === 'text' || elem.replacement_type === 'textarea'
              ? String(elem.current_value)
              : null,
          date_value: elem.replacement_type === 'date' ? String(elem.current_value) : null,
          url_value: elem.replacement_type === 'url' ? String(elem.current_value) : null,
          table_value: elem.replacement_type === 'table' ? elem.current_value : null,
          image_mode: 'preserve_aspect',
          confirmed: elem.confidence !== 'Needs confirmation',
        };
      }
    }
    return map;
  });

  const [imagePreviews, setImagePreviews] = useState<Record<string, string>>({});
  const [uploadedImageMeta, setUploadedImageMeta] = useState<
    Record<string, { width: number; height: number; format: string; size_bytes?: number }>
  >({});
  const [uploadingImage, setUploadingImage] = useState<Record<string, boolean>>({});

  const currentEventTitle =
    mods['event_title']?.text_value ||
    String(analysis.elements.find((e) => e.id === 'event_title')?.current_value || '');

  const updateMod = (elementId: string, partial: Partial<ElementModification>) => {
    setMods((prev) => ({
      ...prev,
      [elementId]: {
        ...prev[elementId],
        ...partial,
      },
    }));
  };

  const handleImageFileSelect = async (elementId: string, file: File) => {
    try {
      setUploadingImage((prev) => ({ ...prev, [elementId]: true }));
      const uploaded = await uploadImage(file);
      setImagePreviews((prev) => ({ ...prev, [elementId]: uploaded.thumbnail }));
      setUploadedImageMeta((prev) => ({
        ...prev,
        [elementId]: {
          width: uploaded.width,
          height: uploaded.height,
          format: uploaded.format,
          size_bytes: uploaded.size_bytes,
        },
      }));
      // Preserve original uploaded image file directly; do NOT send thumbnail as image_base64
      updateMod(elementId, {
        image_file_id: uploaded.image_file_id,
        image_base64: undefined,
      });
    } catch (err: any) {
      alert(`Failed to upload image: ${err.message}`);
    } finally {
      setUploadingImage((prev) => ({ ...prev, [elementId]: false }));
    }
  };

  const handleContinue = () => {
    const modArray = Object.values(mods);
    onContinueToReview(modArray);
  };

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Top Controls */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 mb-8">
        <div>
          <button
            onClick={onBack}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 transition mb-2 cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Checklist
          </button>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            Enter Replacement Values
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Fill in replacement details for the{' '}
            <strong className="text-slate-700">{selectedElements.length} selected elements</strong>.
          </p>
        </div>

        <button
          onClick={handleContinue}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-sm shadow-sm transition cursor-pointer"
        >
          <span>Continue to Review Changes</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>

      {/* Dynamic Form Cards */}
      <div className="space-y-6">
        {selectedElements.map((elem) => {
          const mod = mods[elem.id] || {
            element_id: elem.id,
            replacement_type: elem.replacement_type,
          };

          return (
            <div
              key={elem.id}
              className="bg-white rounded-2xl border border-slate-200/90 shadow-2xs p-6 space-y-4"
            >
              {/* Field Header */}
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-base text-slate-900">{elem.label}</span>
                    <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 font-mono">
                      {elem.replacement_type}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">{elem.location}</p>
                </div>

                {/* Retain Existing Value button for text/date */}
                {(elem.replacement_type === 'text' ||
                  elem.replacement_type === 'textarea' ||
                  elem.replacement_type === 'date' ||
                  elem.replacement_type === 'url') && (
                  <button
                    onClick={() => {
                      if (elem.replacement_type === 'date') {
                        updateMod(elem.id, { date_value: String(elem.current_value) });
                      } else if (elem.replacement_type === 'url') {
                        updateMod(elem.id, { url_value: String(elem.current_value) });
                      } else {
                        updateMod(elem.id, { text_value: String(elem.current_value) });
                      }
                    }}
                    className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800 bg-slate-100 hover:bg-slate-200 px-2.5 py-1 rounded-lg transition cursor-pointer"
                    title="Reset to document's original value"
                  >
                    <RefreshCw className="w-3 h-3" />
                    Reset to Original
                  </button>
                )}
              </div>

              {/* Needs confirmation notice if applicable */}
              {elem.confidence === 'Needs confirmation' && (
                <div className="p-3 bg-amber-50 rounded-xl border border-amber-200 text-amber-900 text-xs flex items-start gap-2.5">
                  <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold">Confirmation Required</p>
                    <p className="mt-0.5 text-amber-800">
                      {elem.confirmation_prompt ||
                        'Please verify this element before applying modifications.'}
                    </p>
                    <label className="inline-flex items-center gap-1.5 mt-2 font-medium cursor-pointer">
                      <input
                        type="checkbox"
                        checked={!!mod.confirmed}
                        onChange={(e) => updateMod(elem.id, { confirmed: e.target.checked })}
                        className="rounded text-teal-600 focus:ring-teal-500"
                      />
                      <span>I confirm modifying this element</span>
                    </label>
                  </div>
                </div>
              )}

              {/* Dynamic Controls based on replacement_type */}

              {/* 1. TEXT INPUT */}
              {elem.replacement_type === 'text' && (
                <div>
                  <div className="text-xs text-slate-500 mb-1.5 flex justify-between">
                    <span>Replacement Text</span>
                    <span className="text-slate-400">Current: {String(elem.current_value)}</span>
                  </div>
                  <input
                    type="text"
                    value={mod.text_value ?? ''}
                    onChange={(e) => updateMod(elem.id, { text_value: e.target.value })}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-slate-50/50 focus:bg-white focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 text-slate-900 transition"
                    placeholder="Enter new text..."
                  />
                </div>
              )}

              {/* FEATURE 2: ANNEXURE VII AI SDG SECTION */}
              {elem.id === 'annexure_vii_sdg_section' && (
                <SDGEditor
                  initialTitle={mod.event_title || currentEventTitle}
                  initialSelectedSdgs={mod.selected_sdgs || [4, 9]}
                  initialParagraph={mod.sdg_paragraph || mod.text_value || String(elem.current_value || '')}
                  onChange={(sdgData) =>
                    updateMod(elem.id, {
                      selected_sdgs: sdgData.selectedSdgs,
                      event_title: sdgData.eventTitle,
                      sdg_paragraph: sdgData.sdgParagraph,
                      text_value: sdgData.sdgParagraph,
                    })
                  }
                />
              )}

              {/* 2. TEXTAREA (Standard) */}
              {elem.replacement_type === 'textarea' &&
                elem.id !== 'annexure_vii_description' &&
                elem.id !== 'annexure_vii_sdg_section' && (
                <div>
                  <div className="text-xs text-slate-500 mb-1.5 flex justify-between">
                    <span>Multiline Content</span>
                    <span className="text-slate-400">Preserves paragraph line-breaks</span>
                  </div>
                  <textarea
                    rows={4}
                    value={mod.text_value ?? ''}
                    onChange={(e) => updateMod(elem.id, { text_value: e.target.value })}
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-slate-50/50 focus:bg-white focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 text-slate-900 transition font-sans"
                    placeholder="Enter updated paragraphs..."
                  />
                </div>
              )}

              {/* 3. DATE INPUT */}
              {elem.replacement_type === 'date' && (
                <div>
                  <div className="text-xs text-slate-500 mb-1.5 flex justify-between">
                    <span>Event Date</span>
                    <span className="text-slate-400">Original: {String(elem.current_value)}</span>
                  </div>
                  <input
                    type="text"
                    value={mod.date_value ?? ''}
                    onChange={(e) => updateMod(elem.id, { date_value: e.target.value })}
                    className="w-full max-w-sm px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-slate-50/50 focus:bg-white focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 text-slate-900 transition"
                    placeholder="e.g. 15.10.2026 or 2026-10-15"
                  />
                </div>
              )}

              {/* 4. HYPERLINK / URL */}
              {elem.replacement_type === 'url' && (
                <div>
                  <div className="text-xs text-slate-500 mb-1.5 flex justify-between">
                    <span>Target URL</span>
                    <span className="text-slate-400 truncate max-w-md">
                      Current: {String(elem.current_value)}
                    </span>
                  </div>
                  <div className="relative">
                    <LinkIcon className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="url"
                      value={mod.url_value ?? ''}
                      onChange={(e) => updateMod(elem.id, { url_value: e.target.value })}
                      className="w-full pl-9 pr-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-slate-50/50 focus:bg-white focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 text-slate-900 transition"
                      placeholder="https://drive.google.com/..."
                    />
                  </div>
                </div>
              )}

              {/* FEATURE 1: ANNEXURE IV GALLERY */}
              {elem.id === 'annexure_iv_gallery' && (
                <PhotoGalleryEditor
                  initialPhotos={mod.gallery_photos || []}
                  onChange={(photos) => updateMod(elem.id, { gallery_photos: photos })}
                />
              )}

              {/* 5. IMAGE / LOGO / PHOTOGRAPH (Standard) */}
              {elem.replacement_type === 'image' && elem.id !== 'annexure_iv_gallery' && (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    {/* Current Image */}
                    <div className="p-3 rounded-xl border border-slate-200 bg-slate-50/60 flex flex-col items-center justify-center text-center">
                      <p className="text-xs font-semibold text-slate-500 mb-2">Original Document Image</p>
                      {elem.current_thumbnail ? (
                        <img
                          src={elem.current_thumbnail}
                          alt="Original"
                          className="max-h-28 object-contain rounded border border-slate-200 bg-white"
                        />
                      ) : (
                        <div className="h-28 flex items-center justify-center text-xs text-slate-400">
                          Thumbnail unavailable
                        </div>
                      )}
                      {elem.image_metadata && (
                        <p className="text-2xs text-slate-400 mt-2">
                          {elem.image_metadata.width}x{elem.image_metadata.height}px •{' '}
                          {elem.image_metadata.format}
                        </p>
                      )}
                    </div>

                    {/* Replacement Preview / Upload */}
                    <div className="p-3 rounded-xl border border-dashed border-teal-300 bg-teal-50/30 flex flex-col items-center justify-center text-center">
                      <p className="text-xs font-semibold text-teal-800 mb-2">Replacement Image</p>
                      {imagePreviews[elem.id] ? (
                        <>
                          <img
                            src={imagePreviews[elem.id]}
                            alt="Replacement Preview"
                            className="max-h-28 object-contain rounded border border-teal-200 bg-white"
                          />
                          {uploadedImageMeta[elem.id] && (
                            <p className="text-2xs text-teal-800 font-medium mt-1.5">
                              {uploadedImageMeta[elem.id].width}x{uploadedImageMeta[elem.id].height}px •{' '}
                              {uploadedImageMeta[elem.id].format}{' '}
                              {uploadedImageMeta[elem.id].size_bytes !== undefined
                                ? `(${Math.round(uploadedImageMeta[elem.id].size_bytes! / 1024)} KB)`
                                : ''}
                            </p>
                          )}
                        </>
                      ) : (
                        <div className="h-28 flex flex-col items-center justify-center text-xs text-slate-400">
                          <ImageIcon className="w-8 h-8 text-teal-400 mb-1" />
                          <span>No replacement selected yet</span>
                        </div>
                      )}

                      <label className="mt-2.5 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold transition cursor-pointer shadow-2xs">
                        <Upload className="w-3.5 h-3.5" />
                        {uploadingImage[elem.id] ? 'Uploading...' : 'Upload Replacement'}
                        <input
                          type="file"
                          accept="image/png,image/jpeg,image/jpg"
                          className="hidden"
                          onChange={(e) => {
                            if (e.target.files && e.target.files.length > 0) {
                              handleImageFileSelect(elem.id, e.target.files[0]);
                            }
                          }}
                        />
                      </label>
                    </div>
                  </div>

                  {/* Scaling Mode Selector */}
                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
                    <span className="font-semibold text-slate-700">Scaling Option:</span>
                    <label className="inline-flex items-center gap-1.5 cursor-pointer">
                      <input
                        type="radio"
                        name={`mode_${elem.id}`}
                        value="preserve_aspect"
                        checked={(mod.image_mode || 'preserve_aspect') === 'preserve_aspect'}
                        onChange={() => updateMod(elem.id, { image_mode: 'preserve_aspect' })}
                        className="text-teal-600 focus:ring-teal-500"
                      />
                      <span>Preserve Aspect Ratio (Recommended)</span>
                    </label>
                    <label className="inline-flex items-center gap-1.5 cursor-pointer">
                      <input
                        type="radio"
                        name={`mode_${elem.id}`}
                        value="fit"
                        checked={mod.image_mode === 'fit'}
                        onChange={() => updateMod(elem.id, { image_mode: 'fit' })}
                        className="text-teal-600 focus:ring-teal-500"
                      />
                      <span>Fit within Bounds</span>
                    </label>
                    <label className="inline-flex items-center gap-1.5 cursor-pointer">
                      <input
                        type="radio"
                        name={`mode_${elem.id}`}
                        value="preserve_dimensions"
                        checked={mod.image_mode === 'preserve_dimensions'}
                        onChange={() => updateMod(elem.id, { image_mode: 'preserve_dimensions' })}
                        className="text-teal-600 focus:ring-teal-500"
                      />
                      <span>Keep Exact Original Dimensions</span>
                    </label>
                  </div>
                </div>
              )}

              {/* 6. TABLE EDITOR */}
              {elem.replacement_type === 'table' && (
                <TableEditor
                  tableName={elem.label}
                  headers={elem.table_metadata?.headers || ['SL.No.', 'NAME', 'DATA']}
                  initialData={mod.table_value || elem.current_value}
                  onChange={(newData) => updateMod(elem.id, { table_value: newData })}
                />
              )}
              {/* Optional Page 1 Reference Line text update */}
              {elem.element_ref?.field_paragraph_index !== undefined &&
                elem.replacement_type !== 'text' && (
                  <div className="pt-3 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <span className="text-2xs font-semibold text-slate-500 uppercase tracking-wider block">
                        Page 1 Reference Label (Optional)
                      </span>
                      <span className="text-3xs text-slate-400">
                        Leave blank to retain original Page 1 reference text
                      </span>
                    </div>
                    <input
                      type="text"
                      value={mod.text_value ?? ''}
                      onChange={(e) => updateMod(elem.id, { text_value: e.target.value })}
                      placeholder="e.g. Annexure reference or notes"
                      className="w-full sm:max-w-xs px-3 py-1.5 text-xs rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:border-teal-500 focus:ring-1 focus:ring-teal-500/20 text-slate-800 transition"
                    />
                  </div>
                )}
            </div>
          );
        })}
      </div>

      {/* Bottom Sticky Action Bar */}
      <div className="mt-8 pt-4 border-t border-slate-200 flex items-center justify-between">
        <button
          onClick={onBack}
          className="px-4 py-2 rounded-xl text-slate-700 hover:bg-slate-100 font-semibold text-sm transition cursor-pointer"
        >
          Cancel & Back
        </button>

        <button
          onClick={handleContinue}
          className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-sm shadow-sm transition cursor-pointer"
        >
          <span>Continue to Review Changes</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
