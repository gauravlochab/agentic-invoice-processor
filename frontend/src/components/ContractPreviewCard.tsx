import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { FileText, AlertCircle } from 'lucide-react';

interface ContractPreviewCardProps {
  contractData?: {
    id: string;
    vendor_name: string;
    start_date: string;
    end_date: string;
    currency: string;
    pdf_url?: string;
  };
  matchScore?: number;
  discrepancies?: Array<{
    field: string;
    issue: string;
    severity: string;
    details: string;
  }>;
}

export const ContractPreviewCard: React.FC<ContractPreviewCardProps> = ({
  contractData,
  matchScore,
  discrepancies = []
}) => {
  if (!contractData) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileText className="h-5 w-5" />
            Contract Match
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8 text-gray-500">
            <AlertCircle className="h-12 w-12 mx-auto mb-3 text-gray-400" />
            <p className="text-sm">No contract match found</p>
            <p className="text-xs mt-2">This invoice does not match any contract in the system</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  const matchPercentage = matchScore ? Math.round(matchScore * 100) : 0;
  const matchColor = matchPercentage >= 80 ? 'bg-green-100 text-green-800' : 
                     matchPercentage >= 60 ? 'bg-yellow-100 text-yellow-800' : 
                     'bg-red-100 text-red-800';

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          <span className="flex items-center gap-2">
            <FileText className="h-5 w-5" />
            Contract Match
          </span>
          <Badge className={matchColor}>
            {matchPercentage}% Match
          </Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <label className="text-sm font-medium text-gray-500">Contract ID</label>
          <p className="text-sm font-mono">{contractData.id}</p>
        </div>

        <div>
          <label className="text-sm font-medium text-gray-500">Vendor</label>
          <p className="text-sm">{contractData.vendor_name}</p>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-sm font-medium text-gray-500">Start Date</label>
            <p className="text-sm">{contractData.start_date}</p>
          </div>
          <div>
            <label className="text-sm font-medium text-gray-500">End Date</label>
            <p className="text-sm">{contractData.end_date}</p>
          </div>
        </div>

        <div>
          <label className="text-sm font-medium text-gray-500">Currency</label>
          <p className="text-sm">{contractData.currency}</p>
        </div>

        {contractData.pdf_url && (
          <div>
            <a
              href={contractData.pdf_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 text-sm text-blue-600 hover:text-blue-800 hover:underline"
            >
              <FileText className="h-4 w-4" />
              View Contract PDF
            </a>
          </div>
        )}

        {discrepancies.length > 0 && (
          <div className="mt-4 pt-4 border-t">
            <label className="text-sm font-medium text-gray-700 flex items-center gap-2 mb-3">
              <AlertCircle className="h-4 w-4 text-orange-500" />
              Discrepancies Found
            </label>
            <div className="space-y-2">
              {discrepancies.map((discrepancy, index) => (
                <div 
                  key={index}
                  className="p-3 bg-orange-50 border border-orange-200 rounded-md"
                >
                  <div className="flex items-start gap-2">
                    <Badge 
                      className={
                        discrepancy.severity === 'high' ? 'bg-red-100 text-red-800' :
                        discrepancy.severity === 'medium' ? 'bg-orange-100 text-orange-800' :
                        'bg-yellow-100 text-yellow-800'
                      }
                    >
                      {discrepancy.severity}
                    </Badge>
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-900">
                        {discrepancy.field}
                      </p>
                      <p className="text-xs text-gray-600 mt-1">
                        {discrepancy.issue}
                      </p>
                      <p className="text-xs text-gray-500 mt-1">
                        {discrepancy.details}
                      </p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
};
