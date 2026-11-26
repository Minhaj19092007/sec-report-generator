import React, { useState, useRef } from 'react';
import {
  Upload,
  Trash2,
  ArrowUp,
  ArrowDown,
  Image as ImageIcon,
  AlertCircle,
  Loader2,
  PlusCircle,
} from 'lucide-react';
import type { PhotoGalleryItem } from '../types';
import { uploadGalleryPhotos } from '../services/api';

interface PhotoGalleryEditorProps {
  initialPhotos?: PhotoGalleryItem[];
  onChange: (photos: PhotoGalleryItem[]) => void;
}

export const PhotoGalleryEditor: React.FC<PhotoGalleryEditorProps> = ({
  initialPhotos = [],
  onChange,
}) => {
  const [photos, setPhotos] = useState<PhotoGalleryItem[]>(initialPhotos);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const processFiles = async (selectedFiles: FileList | File[]) => {
    const fileList = Array.from(selectedFiles);
    if (fileList.length === 0) return;

    setErrorMessage(null);
    setIsUploading(true);

    try {
      let newItems: PhotoGalleryItem[] = [];
      try {
        newItems = await uploadGalleryPhotos(fileList, photos.length);
      } catch (uploadErr: any) {
        // Fallback: direct multipart fetch with both 'files' and 'photos'
        const formData = new FormData();
        fileList.forEach((f) => {
          formData.append('files', f);
          formData.append('photos', f);
        });
        formData.append('start_order', String(photos.length));

        const res = await fetch('/api/gallery/upload-photos', {
          method: 'POST',
          body: formData,
        });

        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData.detail || uploadErr.message || 'Failed to upload photographs.');
        }
        newItems = await res.json();
      }

      setPhotos((prev) => {
        const updated = [...prev, ...newItems].map((item, idx) => ({
          ...item,
          order: idx + 1,
        }));
        onChange(updated);
        return updated;
      });
    } catch (err: any) {
      console.error('Photo gallery upload error:', err);
      setErrorMessage(err.message || 'Failed to upload photographs.');
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleFilesSelected = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      processFiles(e.target.files);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      processFiles(e.dataTransfer.files);
    }
  };

  const handleMoveUp = (index: number) => {
    if (index === 0) return;
    const updated = [...photos];
    const temp = updated[index];
    updated[index] = updated[index - 1];
    updated[index - 1] = temp;
    const reordered = updated.map((item, idx) => ({ ...item, order: idx + 1 }));
    setPhotos(reordered);
    onChange(reordered);
  };

  const handleMoveDown = (index: number) => {
    if (index >= photos.length - 1) return;
    const updated = [...photos];
    const temp = updated[index];
    updated[index] = updated[index + 1];
    updated[index + 1] = temp;
    const reordered = updated.map((item, idx) => ({ ...item, order: idx + 1 }));
    setPhotos(reordered);
    onChange(reordered);
  };

  const handleRemove = (index: number) => {
    const updated = photos.filter((_, idx) => idx !== index).map((item, idx) => ({
      ...item,
      order: idx + 1,
    }));
    setPhotos(updated);
    onChange(updated);
  };

  const handleCaptionChange = (index: number, newCaption: string) => {
    const updated = photos.map((item, idx) => {
      if (idx === index) {
        return { ...item, caption: newCaption };
      }
      return item;
    });
    setPhotos(updated);
    onChange(updated);
  };

  const formatFileSize = (bytes?: number) => {
    if (!bytes) return '';
    if (bytes >= 1024 * 1024) {
      return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }
    return `${Math.round(bytes / 1024)} KB`;
  };

  return (
    <div className="space-y-4 bg-slate-50/70 p-5 rounded-2xl border border-slate-200">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-200 pb-3">
        <div>
          <h4 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <ImageIcon className="w-4 h-4 text-teal-600" />
            Annexure IV — Unlimited Vertical Photograph Gallery
          </h4>
          <p className="text-xs text-slate-500 mt-0.5">
            Upload unlimited event photos. Each photo will be cleanly placed vertically, centered, with preserved aspect-ratio and optional captions.
          </p>
        </div>

        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={isUploading}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold shadow-xs transition disabled:opacity-50 cursor-pointer self-start sm:self-auto"
        >
          {isUploading ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <PlusCircle className="w-3.5 h-3.5" />
          )}
          <span>{photos.length > 0 ? 'Add More Photos' : 'Upload Photographs'}</span>
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept="image/png,image/jpeg,image/jpg"
          multiple
          className="hidden"
          onChange={handleFilesSelected}
        />
      </div>

      {errorMessage && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-xl text-xs text-red-700 flex items-start gap-2">
          <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
          <span>{errorMessage}</span>
        </div>
      )}

      {photos.length === 0 ? (
        <div
          onClick={() => fileInputRef.current?.click()}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={`border-2 border-dashed rounded-xl p-8 text-center bg-white cursor-pointer transition flex flex-col items-center justify-center gap-2 ${
            isDragging ? 'border-teal-500 bg-teal-50/20' : 'border-slate-300 hover:border-teal-500'
          }`}
        >
          <Upload className={`w-8 h-8 ${isDragging ? 'text-teal-600' : 'text-slate-400'}`} />
          <div className="text-xs font-semibold text-slate-700">
            Click to upload photographs or drag and drop
          </div>
          <div className="text-[11px] text-slate-400">
            Select multiple photos at once. PNG, JPG or JPEG up to 15MB each.
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-600 font-medium px-1">
            <span>
              {photos.length} photograph{photos.length === 1 ? '' : 's'} added (ordered vertically)
            </span>
            <span className="text-[11px] text-slate-400">
              Drag or use arrows to change order in the exported report
            </span>
          </div>

          <div className="space-y-2.5">
            {photos.map((photo, idx) => (
              <div
                key={photo.image_file_id || idx}
                className="bg-white rounded-xl border border-slate-200 p-3 flex flex-col sm:flex-row items-start sm:items-center gap-3 shadow-2xs hover:border-slate-300 transition"
              >
                {/* Index badge & controls */}
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className="w-6 h-6 rounded-full bg-slate-100 border border-slate-200 text-slate-700 text-xs font-bold flex items-center justify-center">
                    {idx + 1}
                  </span>
                  <div className="flex flex-col gap-0.5">
                    <button
                      type="button"
                      disabled={idx === 0}
                      onClick={() => handleMoveUp(idx)}
                      title="Move up"
                      className="p-1 rounded hover:bg-slate-100 text-slate-500 hover:text-slate-900 disabled:opacity-30 cursor-pointer"
                    >
                      <ArrowUp className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={idx === photos.length - 1}
                      onClick={() => handleMoveDown(idx)}
                      title="Move down"
                      className="p-1 rounded hover:bg-slate-100 text-slate-500 hover:text-slate-900 disabled:opacity-30 cursor-pointer"
                    >
                      <ArrowDown className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Thumbnail */}
                <div className="w-20 h-20 rounded-lg bg-slate-100 border border-slate-200 overflow-hidden shrink-0 flex items-center justify-center">
                  {photo.thumbnail ? (
                    <img
                      src={photo.thumbnail}
                      alt={photo.filename || `Photo ${idx + 1}`}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <ImageIcon className="w-6 h-6 text-slate-300" />
                  )}
                </div>

                {/* Photo details & Caption input */}
                <div className="flex-1 min-w-0 space-y-1.5 w-full">
                  <div className="flex items-center justify-between gap-2">
                    <div className="text-xs font-semibold text-slate-800 truncate">
                      {photo.filename || `Photograph ${idx + 1}`}
                    </div>
                    <div className="text-[11px] text-slate-400 shrink-0">
                      {photo.width && photo.height ? `${photo.width}×${photo.height}px` : ''}
                      {photo.size_bytes ? ` • ${formatFileSize(photo.size_bytes)}` : ''}
                    </div>
                  </div>

                  <div>
                    <input
                      type="text"
                      placeholder="Optional caption (e.g. Session 1: Hardware Architecture)..."
                      value={photo.caption || ''}
                      onChange={(e) => handleCaptionChange(idx, e.target.value)}
                      className="w-full text-xs px-2.5 py-1.5 rounded-lg border border-slate-200 focus:border-teal-500 focus:ring-1 focus:ring-teal-500 outline-hidden bg-slate-50/50"
                    />
                  </div>
                </div>

                {/* Remove button */}
                <button
                  type="button"
                  onClick={() => handleRemove(idx)}
                  title="Remove photograph"
                  className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition cursor-pointer self-end sm:self-center"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>

          <div className="pt-2 flex justify-between items-center text-[11px] text-slate-400 border-t border-slate-200">
            <span>Dimensions adjusted proportionally to standard 5.25 in vertical column width.</span>
            <button
              type="button"
              onClick={() => {
                setPhotos([]);
                onChange([]);
              }}
              className="text-red-600 hover:underline cursor-pointer"
            >
              Clear All Photos
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
