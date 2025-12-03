/**
 * TypeScript interfaces for contract terms and enhanced discrepancies
 */

export interface ServiceRate {
  service_name: string;
  rate: number;
  unit: string;
  description?: string;
}

export interface PaymentTerms {
  net_days: number;
  discount_percent?: number;
  discount_days?: number;
  late_fee_percent?: number;
}

export interface VolumeDiscount {
  threshold_amount: number;
  discount_percent: number;
}

export interface ContractTerms {
  service_rates: ServiceRate[];
  payment_terms: PaymentTerms;
  covered_services: string[];
  billing_frequency: 'monthly' | 'quarterly' | 'annual' | 'as-needed';
  volume_discounts: VolumeDiscount[];
  max_monthly_amount?: number;
  max_annual_amount?: number;
  special_terms?: string;
  auto_renewal: boolean;
  notice_period_days?: number;
}

export interface Contract {
  id: string;
  vendor_name: string;
  vendor_id?: string;
  start_date: string;
  end_date: string;
  currency: string;
  file_key: string;
  pdf_url?: string;
  parsed_terms: ContractTerms;
  extraction_confidence?: number;
  review_status?: 'extracted' | 'reviewed' | 'approved';
  last_reviewed_date?: string;
  created_at: string;
  is_active?: boolean;
}

export type DiscrepancyCategory = 
  | 'rate' 
  | 'service_coverage' 
  | 'payment_terms' 
  | 'quantity' 
  | 'frequency' 
  | 'date' 
  | 'currency'
  | 'vendor'
  | 'other';

export type DiscrepancySeverity = 'critical' | 'high' | 'medium' | 'low';

export type SuggestedAction = 'accept' | 'override' | 'escalate';

export interface EnhancedDiscrepancy {
  id: string;
  category: DiscrepancyCategory;
  field: string;
  invoice_value?: string;
  contract_value?: string;
  severity: DiscrepancySeverity;
  details: string;
  suggested_action?: SuggestedAction;
  auto_resolvable: boolean;
}

export interface FieldMatchDetail {
  field: string;
  priority: 'high' | 'medium' | 'low';
  invoiceValue: string | number | null;
  contractValue: string | number | null;
  matchScore: number; // 0-100
  status: 'match' | 'partial' | 'mismatch';
  notes?: string;
}

export interface EnhancedMatchAnalysis {
  overallScore: number;
  fieldMatches: FieldMatchDetail[];
  discrepancies: EnhancedDiscrepancy[];
  matchedFieldsCount: number;
  totalFieldsCount: number;
}

export interface InvoiceContractComparison {
  invoice: {
    id: string;
    vendor_name: string;
    invoice_number: string;
    invoice_date: string;
    currency: string;
    total: number;
    payment_terms?: string;
    line_items: Array<{
      description: string;
      quantity?: number;
      unit_price?: number;
      amount?: number;
    }>;
  };
  contract: {
    id: string;
    vendor_name: string;
    start_date: string;
    end_date: string;
    currency: string;
    parsed_terms: ContractTerms;
  };
  match_score: number;
  status: 'VALIDATED' | 'VALIDATION_FAILED';
  discrepancies: EnhancedDiscrepancy[];
  previous_invoice_dates: string[];
  // Enhanced field matching (optional, added for new functionality)
  field_matches?: FieldMatchDetail[];
  matched_count?: number;
  total_count?: number;
}
