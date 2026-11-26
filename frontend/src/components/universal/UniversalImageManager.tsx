import React, { useState } from 'react';
import {
  Image as ImageIcon,
  Upload,
  Trash2,
  AlertTriangle,
  CheckCircle2,
} from 'lucide-react';
import type {
  DocumentStructuralModel,
  ImageElement,
  OperationPlan,
  UniversalOperation,
} from '../../types';
import { uploadImage, executeOperationPlan } from '../../services/api';

interface UniversalImageManagerProps {
  model: DocumentStructuralModel;
  onModelUpdated: (updatedModel: DocumentStructuralModel) => void;
}

export const UniversalImageManager: React.FC<UniversalImageManagerProps> = ({
  model,
  onModelUpdated,
}) => {
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>, targetImg: ImageElement) => {
    if (!e.target.files || e.target.files.length === 0) return;
    const file = e.target.files[0];

    setError(null);
    setSuccess(null);
    setIsUploading(true);

    try {
      const imgRes = await uploadImage(file);
      const op: UniversalOperation = {
        op_id: `op_rep_img_${Date.now()}`,
        op_type: 'image_replace',
        description: `Replace image at ${targetImg.location}`,
        target_element_ids: [targetImg.image_id],
        parameters: {
          image_id: targetImg.image_id,
          r_id: targetImg.r_id,
          new_image_file_id: imgRes.image_file_id,
        },
      };

      const plan: OperationPlan = {
        plan_id: `plan_${Date.now()}`,
        session_id: model.session_id,
        user_instruction: `Replace image at ${targetImg.location}`,
        operations: [op],
        preview_items: [],
        affected_counts: {},
        requires_confirmation: false,
        warnings: [],
      };

      const updated = await executeOperationPlan(model.session_id, plan, true);
      onModelUpdated(updated);
      setSuccess(`Successfully replaced image at ${targetImg.location}!`);
    } catch (err: any) {
      setError(err.message || 'Image replacement failed.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleRemoveImage = async (targetImg: ImageElement) => {
    if (!window.confirm(`Are you sure you want to remove the image at ${targetImg.location}?`)) return;

    setError(null);
    setSuccess(null);
    setIsUploading(true);

    try {
      const op: UniversalOperation = {
        op_id: `op_rem_img_${Date.now()}`,
        op_type: 'image_remove',
        description: `Remove image at ${targetImg.location}`,
        target_element_ids: [targetImg.image_id],
        parameters: {
          image_id: targetImg.image_id,
          r_id: targetImg.r_id,
        },
        is_destructive: true,
      };

      const plan: OperationPlan = {
        plan_id: `plan_${Date.now()}`,
        session_id: model.session_id,
        user_instruction: `Remove image at ${targetImg.location}`,
        operations: [op],
        preview_items: [],
        affected_counts: {},
        requires_confirmation: false,
        warnings: [],
      };

      const updated = await executeOperationPlan(model.session_id, plan, true);
      onModelUpdated(updated);
      setSuccess(`Successfully removed image from ${targetImg.location}!`);
    } catch (err: any) {
      setError(err.message || 'Image removal failed.');
    } finally {
      setIsUploading(false);
    }
  };

  if (model.images.length === 0) {
    return (
      <div className="bg-white p-12 rounded-2xl border border-gray-200 text-center text-gray-500">
        <ImageIcon className="w-10 h-10 mx-auto text-gray-300 mb-2" />
        <p className="text-sm font-semibold text-gray-700">No embedded images detected in this document.</p>
        <p className="text-xs text-gray-400 mt-1">Images inside paragraphs or tables will appear here.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-xs flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-emerald-50 text-emerald-700 rounded-xl">
            <ImageIcon className="w-5 h-5" />
          </div>
          <div>
            <div className="text-sm font-bold text-gray-900">
              Media & Image Inventory ({model.images.length} images)
            </div>
            <div className="text-xs text-gray-500">
              Select any image to replace it while preserving its exact document layout and aspect ratio.
            </div>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-50 text-red-700 text-xs border border-red-200 rounded-xl flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}
      {success && (
        <div className="p-3 bg-emerald-50 text-emerald-700 text-xs border border-emerald-200 rounded-xl flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          {success}
        </div>
      )}

      {/* Grid of Images */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
        {model.images.map((img) => (
          <div
            key={img.image_id}
            className="bg-white rounded-2xl border border-gray-200 shadow-xs overflow-hidden flex flex-col justify-between hover:border-emerald-300 transition-colors"
          >
            <div className="p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-gray-800">
                  Image #{img.image_index + 1}
                </span>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-gray-100 text-gray-600">
                  {img.width_px} × {img.height_px} ({img.format})
                </span>
              </div>

              <div className="h-44 bg-gray-50 rounded-xl border border-gray-100 flex items-center justify-center overflow-hidden">
                {img.thumbnail ? (
                  <img
                    src={img.thumbnail}
                    alt={img.caption || 'Document Image'}
                    className="max-h-full max-w-full object-contain"
                  />
                ) : (
                  <div className="text-center text-gray-400">
                    <ImageIcon className="w-8 h-8 mx-auto mb-1 text-gray-300" />
                    <span className="text-[11px]">No preview available</span>
                  </div>
                )}
              </div>

              <div className="space-y-1">
                <div className="text-[11px] text-gray-500 font-medium">
                  Location: <span className="text-gray-700">{img.location}</span>
                </div>
                {img.caption && (
                  <div className="text-[11px] text-gray-600 italic line-clamp-2">
                    "{img.caption}"
                  </div>
                )}
              </div>
            </div>

            <div className="p-3 bg-gray-50/70 border-t border-gray-100 flex items-center justify-between gap-2">
              <label className="cursor-pointer flex-1 text-center px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-lg transition-colors flex items-center justify-center gap-1.5">
                <Upload className="w-3.5 h-3.5" />
                Replace Image
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/jpg"
                  className="hidden"
                  onChange={(e) => handleImageUpload(e, img)}
                  disabled={isUploading}
                />
              </label>

              <button
                onClick={() => handleRemoveImage(img)}
                disabled={isUploading}
                className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                title="Remove image"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
