import React, { useState } from 'react';
import { CheckCircle, AlertTriangle, XCircle, ChevronDown, ChevronUp } from 'lucide-react';

export interface FieldMatchDetail {
  field: string;
  priority: 'high' | 'medium' | 'low';
  invoiceValue: string | number | null;
  contractValue: string | number | null;
  matchScore: number; // 0-100
  status: 'match' | 'partial' | 'mismatch';
  notes?: string;
}

interface FieldMatchingTableProps {
  fieldMatches: FieldMatchDetail[];
  overallScore: number;
}

export const FieldMatchingTable: React.FC<FieldMatchingTableProps> = ({
  fieldMatches,
  overallScore
}) => {
  const [expandedRows, setExpandedRows] = useState<Set<string>>(new Set());
  const [showLowPriority, setShowLowPriority] = useState(false);

  const toggleRow = (field: string) => {
    const newExpanded = new Set(expandedRows);
    if (newExpanded.has(field)) {
      newExpanded.delete(field);
    } else {
      newExpanded.add(field);
    }
    setExpandedRows(newExpanded);
  };

  const getMatchIcon = (status: string) => {
    switch (status) {
      case 'match':
        return <CheckCircle className="h-4 w-4 text-green-600" />;
      case 'partial':
        return <AlertTriangle className="h-4 w-4 text-yellow-600" />;
      case 'mismatch':
        return <XCircle className="h-4 w-4 text-red-600" />;
      default:
        return null;
    }
  };

  const getMatchColor = (score: number): string => {
    if (score >= 95) return 'bg-green-50 border-green-200';
    if (score >= 70) return 'bg-yellow-50 border-yellow-200';
    return 'bg-red-50 border-red-200';
  };

  const getScoreTextColor = (score: number): string => {
    if (score >= 95) return 'text-green-700';
    if (score >= 70) return 'text-yellow-700';
    return 'text-red-700';
  };

  const formatValue = (value: string | number | null): string => {
    if (value === null || value === undefined) return '—';
    if (typeof value === 'number') return value.toLocaleString();
    return String(value);
  };

  const getFieldDisplayName = (field: string): string => {
    const displayNames: Record<string, string> = {
      vendor_name: 'Vendor Name',
      currency: 'Currency',
      invoice_total: 'Invoice Total',
      invoice_date: 'Invoice Date',
      payment_terms: 'Payment Terms',
      invoice_number: 'Invoice Number',
      po_number: 'PO Number',
      due_date: 'Due Date',
      tax_amount: 'Tax Amount',
      subtotal: 'Subtotal',
    };
    return displayNames[field] || field.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
  };

  // Filter fields by priority
  const highPriorityFields = fieldMatches.filter(f => f.priority === 'high');
  const mediumPriorityFields = fieldMatches.filter(f => f.priority === 'medium');
  const lowPriorityFields = fieldMatches.filter(f => f.priority === 'low');

  const visibleFields = showLowPriority 
    ? fieldMatches 
    : [...highPriorityFields, ...mediumPriorityFields];

  const matchedCount = fieldMatches.filter(f => f.status === 'match').length;
  const totalCount = fieldMatches.length;

  return (
    <div className="space-y-4">
      {/* Summary Header */}
      <div className={`p-4 border-2 rounded-lg ${getMatchColor(overallScore)}`}>
        <div className="flex items-center justify-between">
          <div>
            <h3 className={`text-lg font-semibold ${getScoreTextColor(overallScore)}`}>
              Field Matching Analysis
            </h3>
            <p className="text-sm text-gray-600 mt-1">
              {matchedCount} of {totalCount} fields matched
            </p>
          </div>
          <div className="text-right">
            <div className={`text-3xl font-bold ${getScoreTextColor(overallScore)}`}>
              {overallScore}%
            </div>
            <div className="text-xs text-gray-600">Overall Match</div>
          </div>
        </div>
      </div>

      {/* Field Matching Table */}
      <div className="border rounded-lg overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-semibold text-gray-600 uppercase tracking-wider">
                Field
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-gray-600 uppercase tracking-wider">
                Invoice Value
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-gray-600 uppercase tracking-wider">
                Contract Value
              </th>
              <th className="px-4 py-3 text-center text-xs font-semibold text-gray-600 uppercase tracking-wider">
                Match %
              </th>
              <th className="px-4 py-3 text-center text-xs font-semibold text-gray-600 uppercase tracking-wider w-12">
                
              </th>
            </tr>
          </thead>
          <tbody className="bg-white divide-y divide-gray-200">
            {visibleFields.map((field, index) => (
              <React.Fragment key={field.field}>
                <tr 
                  className={`hover:bg-gray-50 transition-colors ${
                    field.priority === 'high' ? 'font-medium' : ''
                  }`}
                >
                  <td className="px-4 py-3 text-sm">
                    <div className="flex items-center gap-2">
                      {getMatchIcon(field.status)}
                      <span>{getFieldDisplayName(field.field)}</span>
                      {field.priority === 'high' && (
                        <span className="px-2 py-0.5 text-xs bg-blue-100 text-blue-700 rounded">
                          Key
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-900">
                    {formatValue(field.invoiceValue)}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-900">
                    {formatValue(field.contractValue)}
                  </td>
                  <td className="px-4 py-3 text-center">
                    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                      field.matchScore >= 95 ? 'bg-green-100 text-green-800' :
                      field.matchScore >= 70 ? 'bg-yellow-100 text-yellow-800' :
                      'bg-red-100 text-red-800'
                    }`}>
                      {field.matchScore}%
                    </span>
                  </td>
                  <td className="px-4 py-3 text-center">
                    {field.notes && (
                      <button
                        onClick={() => toggleRow(field.field)}
                        className="text-gray-400 hover:text-gray-600 transition-colors"
                      >
                        {expandedRows.has(field.field) ? (
                          <ChevronUp className="h-4 w-4" />
                        ) : (
                          <ChevronDown className="h-4 w-4" />
                        )}
                      </button>
                    )}
                  </td>
                </tr>
                {/* Expanded notes row */}
                {expandedRows.has(field.field) && field.notes && (
                  <tr>
                    <td colSpan={5} className="px-4 py-2 bg-gray-50">
                      <div className="text-xs text-gray-600 italic">
                        📝 {field.notes}
                      </div>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>

      {/* Show/Hide Low Priority Toggle */}
      {lowPriorityFields.length > 0 && (
        <button
          onClick={() => setShowLowPriority(!showLowPriority)}
          className="w-full px-4 py-2 text-sm text-gray-600 hover:text-gray-900 hover:bg-gray-50 border border-gray-200 rounded-lg transition-colors flex items-center justify-center gap-2"
        >
          {showLowPriority ? (
            <>
              <ChevronUp className="h-4 w-4" />
              Hide {lowPriorityFields.length} low priority fields
            </>
          ) : (
            <>
              <ChevronDown className="h-4 w-4" />
              Show {lowPriorityFields.length} additional fields
            </>
          )}
        </button>
      )}

      {/* Legend */}
      <div className="flex items-center gap-4 text-xs text-gray-600 pt-2">
        <div className="flex items-center gap-1">
          <CheckCircle className="h-3 w-3 text-green-600" />
          <span>Match (95-100%)</span>
        </div>
        <div className="flex items-center gap-1">
          <AlertTriangle className="h-3 w-3 text-yellow-600" />
          <span>Partial (70-94%)</span>
        </div>
        <div className="flex items-center gap-1">
          <XCircle className="h-3 w-3 text-red-600" />
          <span>Mismatch (&lt;70%)</span>
        </div>
      </div>
    </div>
  );
};

export default FieldMatchingTable;
