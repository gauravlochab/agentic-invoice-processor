import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { FileText } from 'lucide-react';

interface DocumentInfoCardProps {
  documentId: string;
  fileName: string;
  extractedText: string;
}

export const DocumentInfoCard: React.FC<DocumentInfoCardProps> = ({
  documentId,
  fileName,
  extractedText
}) => {
  // Show first 200 characters of extracted text as preview
  const safeExtractedText = extractedText ?? '';
  const textPreview = safeExtractedText.length > 200 
    ? safeExtractedText.substring(0, 200) + '...'
    : safeExtractedText;

  return (
    <Card className="mb-4">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <FileText className="h-5 w-5" />
          Document Information
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div>
          <label className="text-sm font-medium text-gray-500">Document ID</label>
          <p className="text-sm font-mono">{documentId}</p>
        </div>
        
        <div>
          <label className="text-sm font-medium text-gray-500">File Name</label>
          <p className="text-sm">{fileName}</p>
        </div>
        
        <div>
          <label className="text-sm font-medium text-gray-500">Extracted Text (Preview)</label>
          <div className="mt-1 p-3 bg-gray-50 rounded-md border border-gray-200">
            <p className="text-xs text-gray-700 whitespace-pre-wrap font-mono">
              {textPreview}
            </p>
          </div>
        </div>
      </CardContent>
    </Card>
  );
};
