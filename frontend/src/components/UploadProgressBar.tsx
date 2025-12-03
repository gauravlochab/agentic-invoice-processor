import React from 'react';
import { Loader2, CheckCircle, AlertCircle, Upload, FileSearch, Sparkles } from 'lucide-react';

export type UploadStage = 'uploading' | 'processing' | 'extracting' | 'complete' | 'error';

interface UploadProgressBarProps {
  stage: UploadStage;
  progress: number;
  message: string;
  fileName?: string;
  error?: string;
}

export const UploadProgressBar: React.FC<UploadProgressBarProps> = ({
  stage,
  progress,
  message,
  fileName,
  error
}) => {
  const getStageColor = (): string => {
    switch (stage) {
      case 'uploading':
        return 'bg-blue-500';
      case 'processing':
        return 'bg-purple-500';
      case 'extracting':
        return 'bg-indigo-500';
      case 'complete':
        return 'bg-green-500';
      case 'error':
        return 'bg-red-500';
      default:
        return 'bg-gray-500';
    }
  };

  const getStageIcon = () => {
    switch (stage) {
      case 'uploading':
        return <Upload className="h-4 w-4" />;
      case 'processing':
        return <FileSearch className="h-4 w-4" />;
      case 'extracting':
        return <Sparkles className="h-4 w-4" />;
      case 'complete':
        return <CheckCircle className="h-4 w-4" />;
      case 'error':
        return <AlertCircle className="h-4 w-4" />;
      default:
        return <Loader2 className="h-4 w-4 animate-spin" />;
    }
  };

  const getStageBgColor = (): string => {
    switch (stage) {
      case 'uploading':
        return 'bg-blue-50 border-blue-200';
      case 'processing':
        return 'bg-purple-50 border-purple-200';
      case 'extracting':
        return 'bg-indigo-50 border-indigo-200';
      case 'complete':
        return 'bg-green-50 border-green-200';
      case 'error':
        return 'bg-red-50 border-red-200';
      default:
        return 'bg-gray-50 border-gray-200';
    }
  };

  const getStageTextColor = (): string => {
    switch (stage) {
      case 'uploading':
        return 'text-blue-700';
      case 'processing':
        return 'text-purple-700';
      case 'extracting':
        return 'text-indigo-700';
      case 'complete':
        return 'text-green-700';
      case 'error':
        return 'text-red-700';
      default:
        return 'text-gray-700';
    }
  };

  return (
    <div className={`border rounded-lg p-3 ${getStageBgColor()}`}>
      {/* Header with icon and stage info */}
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <div className={getStageTextColor()}>
            {stage === 'uploading' || stage === 'processing' || stage === 'extracting' ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              getStageIcon()
            )}
          </div>
          <span className={`text-sm font-medium ${getStageTextColor()}`}>
            {message}
          </span>
        </div>
        <span className={`text-xs font-semibold ${getStageTextColor()}`}>
          {progress}%
        </span>
      </div>

      {/* Progress bar */}
      <div className="w-full bg-white rounded-full h-2 overflow-hidden shadow-inner">
        <div
          className={`h-full ${getStageColor()} transition-all duration-300 ease-out`}
          style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
        />
      </div>

      {/* File name (if provided) */}
      {fileName && (
        <div className="mt-2 text-xs text-gray-600 truncate">
          📄 {fileName}
        </div>
      )}

      {/* Error message (if error) */}
      {error && stage === 'error' && (
        <div className="mt-2 text-xs text-red-600">
          {error}
        </div>
      )}

      {/* Stage indicators */}
      {stage !== 'error' && stage !== 'complete' && (
        <div className="mt-3 flex items-center justify-between text-xs">
          <div className={`flex items-center gap-1 ${progress >= 0 ? getStageTextColor() : 'text-gray-400'}`}>
            <Upload className="h-3 w-3" />
            <span>Upload</span>
          </div>
          <div className={`flex items-center gap-1 ${progress >= 30 ? getStageTextColor() : 'text-gray-400'}`}>
            <FileSearch className="h-3 w-3" />
            <span>Process</span>
          </div>
          <div className={`flex items-center gap-1 ${progress >= 60 ? getStageTextColor() : 'text-gray-400'}`}>
            <Sparkles className="h-3 w-3" />
            <span>Extract</span>
          </div>
        </div>
      )}
    </div>
  );
};

export default UploadProgressBar;
