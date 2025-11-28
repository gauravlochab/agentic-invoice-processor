import { AlertCircle, CheckCircle, AlertTriangle, Info } from 'lucide-react';
import { Card, CardContent } from './ui/card';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import type { EnhancedDiscrepancy } from '../types/contract';

interface DiscrepancyCardProps {
  discrepancy: EnhancedDiscrepancy;
  onAccept?: () => void;
  onOverride?: (newValue: any) => void;
  onEscalate?: () => void;
  expanded?: boolean;
}

const severityConfig = {
  critical: {
    icon: AlertCircle,
    color: 'bg-red-100 text-red-800 border-red-200',
    badgeClass: 'bg-red-600 text-white border-red-600',
  },
  high: {
    icon: AlertTriangle,
    color: 'bg-orange-100 text-orange-800 border-orange-200',
    badgeClass: 'bg-orange-600 text-white border-orange-600',
  },
  medium: {
    icon: AlertTriangle,
    color: 'bg-yellow-100 text-yellow-800 border-yellow-200',
    badgeClass: 'bg-yellow-600 text-white border-yellow-600',
  },
  low: {
    icon: Info,
    color: 'bg-blue-100 text-blue-800 border-blue-200',
    badgeClass: 'bg-blue-600 text-white border-blue-600',
  },
};

const categoryLabels: Record<string, string> = {
  rate: 'Rate Mismatch',
  service_coverage: 'Service Coverage',
  payment_terms: 'Payment Terms',
  quantity: 'Quantity Limit',
  frequency: 'Billing Frequency',
  date: 'Date Range',
  currency: 'Currency',
  vendor: 'Vendor',
  other: 'Other',
};

export function DiscrepancyCard({
  discrepancy,
  onAccept,
  onOverride,
  onEscalate,
  expanded = false,
}: DiscrepancyCardProps) {
  const config = severityConfig[discrepancy.severity] || severityConfig.medium;
  const Icon = config.icon;

  return (
    <Card className={`border-l-4 ${config.color}`}>
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          <Icon className="h-5 w-5 mt-0.5 flex-shrink-0" />
          
          <div className="flex-1 min-w-0">
            {/* Header */}
            <div className="flex items-center gap-2 mb-2">
              <Badge className={`text-xs ${config.badgeClass}`}>
                {discrepancy.severity.toUpperCase()}
              </Badge>
              <Badge className="text-xs border-gray-300">
                {categoryLabels[discrepancy.category] || discrepancy.category}
              </Badge>
            </div>

            {/* Details */}
            <p className="text-sm font-medium text-gray-900 mb-2">
              {discrepancy.details}
            </p>

            {/* Values Comparison */}
            {(discrepancy.invoice_value || discrepancy.contract_value) && (
              <div className="bg-white rounded-md p-3 mb-3 text-sm">
                <div className="grid grid-cols-2 gap-4">
                  {discrepancy.invoice_value && (
                    <div>
                      <div className="text-xs text-gray-500 mb-1">Invoice Value</div>
                      <div className="font-mono text-sm text-gray-900">
                        {discrepancy.invoice_value}
                      </div>
                    </div>
                  )}
                  {discrepancy.contract_value && (
                    <div>
                      <div className="text-xs text-gray-500 mb-1">Contract Value</div>
                      <div className="font-mono text-sm text-gray-900">
                        {discrepancy.contract_value}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Actions */}
            <div className="flex flex-wrap gap-2 mt-3">
              {discrepancy.auto_resolvable && onAccept && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={onAccept}
                  className="text-xs"
                >
                  <CheckCircle className="h-3 w-3 mr-1" />
                  Accept
                </Button>
              )}
              
              {discrepancy.suggested_action === 'override' && onOverride && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onOverride(discrepancy.contract_value)}
                  className="text-xs"
                >
                  Override with Contract Value
                </Button>
              )}
              
              {onEscalate && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={onEscalate}
                  className="text-xs"
                >
                  Escalate
                </Button>
              )}
            </div>

            {/* Suggested Action Indicator */}
            {discrepancy.suggested_action && (
              <div className="mt-2 text-xs text-gray-500">
                Suggested: <span className="font-medium capitalize">{discrepancy.suggested_action}</span>
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
