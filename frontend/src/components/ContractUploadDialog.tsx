import React, { useState } from 'react';
import { CheckCircle, AlertCircle, Loader2 } from 'lucide-react';
import { contractsApi } from '../lib/api';
import type { ContractTerms } from '../types/contract';

interface ContractUploadDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess?: () => void;
}

export const ContractUploadDialog: React.FC<ContractUploadDialogProps> = ({
  isOpen,
  onClose,
  onSuccess,
}) => {
  const [file, setFile] = useState<File | null>(null);
  const [vendorName, setVendorName] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [currency, setCurrency] = useState('USD');
  const [autoParse, setAutoParse] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [extractedTerms, setExtractedTerms] = useState<ContractTerms | null>(null);
  const [extractionConfidence, setExtractionConfidence] = useState<number | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  const [error, setError] = useState('');

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const selectedFile = e.target.files[0];
      if (selectedFile.type !== 'application/pdf') {
        setError('Only PDF files are supported');
        return;
      }
      setFile(selectedFile);
      setError('');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!file) {
      setError('Please select a PDF file');
      return;
    }

    if (!vendorName || !startDate || !endDate) {
      setError('All fields are required');
      return;
    }

    if (new Date(startDate) >= new Date(endDate)) {
      setError('End date must be after start date');
      return;
    }

    try {
      setUploading(true);
      setParsing(autoParse);
      setError('');
      setShowPreview(false);

      const result = await contractsApi.upload(file, {
        vendor_name: vendorName,
        start_date: startDate,
        end_date: endDate,
        currency: currency,
        auto_parse: autoParse,
      });

      setParsing(false);

      // Show preview if terms were extracted
      if (autoParse && result.parsed_terms && Object.keys(result.parsed_terms).length > 0) {
        setExtractedTerms(result.parsed_terms);
        setExtractionConfidence(result.extraction_confidence);
        setShowPreview(true);
        return; // Don't close yet - show preview
      }

      // Reset form and close
      handleSuccess();
    } catch (err: any) {
      setError(err.message || 'Failed to upload contract');
      setParsing(false);
    } finally {
      setUploading(false);
    }
  };

  const handleSuccess = () => {
    // Reset form
    setFile(null);
    setVendorName('');
    setStartDate('');
    setEndDate('');
    setCurrency('USD');
    setAutoParse(true);
    setExtractedTerms(null);
    setExtractionConfidence(null);
    setShowPreview(false);

    if (onSuccess) {
      onSuccess();
    }

    onClose();
  };

  const handleClose = () => {
    if (!uploading) {
      setFile(null);
      setError('');
      onClose();
    }
  };

  if (!isOpen) return null;

  return (
    <>
      {/* Background Overlay */}
      <div
        className="fixed inset-0 bg-black/30 backdrop-blur-sm z-[999]"
        onClick={handleClose}
      />

      {/* Dialog - Centered */}
      <div className="fixed inset-0 z-[1000] flex items-center justify-center p-4">
        <div className="bg-white rounded-lg shadow-2xl w-full max-w-lg overflow-y-auto max-h-[90vh]">
          {/* Compact Header */}
          <div className="bg-gradient-to-r from-primary-600 to-primary-500 px-4 py-2.5 rounded-t-lg">
              <h2 className="text-lg font-bold text-white">Upload Contract</h2>
              <p className="text-primary-100 text-xs mt-0.5">
                Add vendor contract for invoice matching
              </p>
            </div>

            {/* Body - Compact Layout */}
            <div className="p-4">
              <form onSubmit={handleSubmit} className="space-y-3">
                {/* Compact File Upload */}
                <div>
                  <label className="block text-xs font-medium text-gray-700 mb-1.5">
                    Contract PDF <span className="text-red-500">*</span>
                  </label>
                  <div className="border-2 border-dashed border-gray-300 rounded-lg p-3 text-center hover:border-primary-500 transition-colors">
                    <input
                      type="file"
                      accept=".pdf"
                      onChange={handleFileChange}
                      className="hidden"
                      id="contract-file-input"
                      disabled={uploading}
                    />
                    <label
                      htmlFor="contract-file-input"
                      className="cursor-pointer block"
                    >
                      {file ? (
                        <div className="flex items-center justify-center gap-2">
                          <svg className="w-6 h-6 text-primary-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                          </svg>
                          <div className="text-left">
                            <p className="text-xs font-medium text-gray-900">{file.name}</p>
                            <p className="text-xs text-gray-500">
                              {(file.size / 1024 / 1024).toFixed(2)} MB
                            </p>
                          </div>
                        </div>
                      ) : (
                        <div>
                          <svg className="mx-auto h-8 w-8 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                          </svg>
                          <p className="mt-1 text-xs text-gray-600">
                            Click to upload PDF
                          </p>
                        </div>
                      )}
                    </label>
                  </div>
                </div>

                {/* Compact Form Fields */}
                <div className="grid grid-cols-2 gap-3">
                  {/* Vendor Name - Full Width */}
                  <div className="col-span-2">
                    <label className="block text-xs font-medium text-gray-700 mb-1">
                      Vendor Name <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="text"
                      value={vendorName}
                      onChange={(e) => setVendorName(e.target.value)}
                      placeholder="e.g., Acme Corporation"
                      className="w-full px-3 py-1.5 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      disabled={uploading}
                      required
                    />
                  </div>

                  {/* Date Range */}
                  <div>
                    <label className="block text-xs font-medium text-gray-700 mb-1">
                      Start Date <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="date"
                      value={startDate}
                      onChange={(e) => setStartDate(e.target.value)}
                      className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      disabled={uploading}
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-gray-700 mb-1">
                      End Date <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="date"
                      value={endDate}
                      onChange={(e) => setEndDate(e.target.value)}
                      className="w-full px-2 py-1.5 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      disabled={uploading}
                      required
                    />
                  </div>

                  {/* Currency - Compact */}
                  <div className="col-span-2">
                    <label className="block text-xs font-medium text-gray-700 mb-1">
                      Currency <span className="text-red-500">*</span>
                    </label>
                    <select
                      value={currency}
                      onChange={(e) => setCurrency(e.target.value)}
                      className="w-full px-3 py-1.5 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      disabled={uploading}
                    >
                      <option value="USD">USD - US Dollar</option>
                      <option value="EUR">EUR - Euro</option>
                      <option value="GBP">GBP - British Pound</option>
                      <option value="INR">INR - Indian Rupee</option>
                      <option value="JPY">JPY - Japanese Yen</option>
                      <option value="CNY">CNY - Chinese Yuan</option>
                    </select>
                  </div>
                </div>

                {/* Auto-Parse Option - Compact */}
                {!showPreview && (
                  <div className="bg-blue-50 border border-blue-200 rounded-md p-2">
                    <label className="flex items-start gap-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={autoParse}
                        onChange={(e) => setAutoParse(e.target.checked)}
                        disabled={uploading}
                        className="mt-0.5 h-4 w-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                      />
                      <div className="flex-1">
                        <div className="text-xs font-medium text-gray-900">
                          Auto-extract contract terms with AI
                        </div>
                      </div>
                    </label>
                  </div>
                )}

                {/* Parsing Progress - Compact */}
                {parsing && (
                  <div className="bg-blue-50 border border-blue-200 rounded-md p-2">
                    <div className="flex items-center gap-2">
                      <Loader2 className="h-4 w-4 text-blue-600 animate-spin" />
                      <div className="text-xs font-medium text-gray-900">
                        Extracting contract terms...
                      </div>
                    </div>
                  </div>
                )}

                {/* Term Preview - Compact */}
                {showPreview && extractedTerms && (
                  <div className="bg-green-50 border border-green-200 rounded-md p-2">
                    <div className="flex items-center gap-2 mb-1.5">
                      <CheckCircle className="h-4 w-4 text-green-600" />
                      <div className="text-xs font-medium text-gray-900">
                        Terms Extracted
                        {extractionConfidence !== null && (
                          <span className="text-gray-600 ml-1">
                            ({(extractionConfidence * 100).toFixed(0)}% confidence)
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="text-xs text-gray-600">
                      Contract saved. You can edit terms later if needed.
                    </div>
                  </div>
                )}

                {/* Error Message - Compact */}
                {error && (
                  <div className="bg-red-50 border border-red-200 rounded-md p-2">
                    <div className="flex items-center gap-2">
                      <AlertCircle className="h-4 w-4 text-red-600 flex-shrink-0" />
                      <p className="text-xs text-red-600">{error}</p>
                    </div>
                  </div>
                )}

                {/* Action Buttons - Compact */}
                <div className="flex gap-2 pt-2">
                  {showPreview ? (
                    <button
                      type="button"
                      onClick={handleSuccess}
                      className="w-full px-4 py-2 text-sm bg-gradient-to-r from-green-600 to-green-500 text-white rounded-lg hover:from-green-700 hover:to-green-600 transition-all font-semibold shadow-md hover:shadow-lg"
                    >
                      <span className="flex items-center justify-center gap-2">
                        <CheckCircle className="h-4 w-4" />
                        Done
                      </span>
                    </button>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={handleClose}
                        disabled={uploading}
                        className="flex-1 px-3 py-2 text-sm border border-gray-300 rounded-md hover:bg-gray-50 transition-colors font-medium text-gray-700 disabled:opacity-50 disabled:cursor-not-allowed"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        disabled={uploading || !file}
                        className="flex-1 px-3 py-2 text-sm bg-gradient-to-r from-primary-600 to-primary-500 text-white rounded-md hover:from-primary-700 hover:to-primary-600 transition-all font-semibold shadow-md hover:shadow-lg disabled:opacity-50 disabled:cursor-not-allowed"
                      >
                        {uploading ? (
                          <span className="flex items-center justify-center gap-2">
                            <Loader2 className="h-4 w-4 animate-spin" />
                            {parsing ? 'Parsing...' : 'Uploading...'}
                          </span>
                        ) : (
                          'Upload'
                        )}
                      </button>
                    </>
                  )}
                </div>
              </form>
          </div>
        </div>
      </div>
    </>
  );
};
