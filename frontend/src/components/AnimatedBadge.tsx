import React from 'react';

interface AnimatedBadgeProps {
  children: React.ReactNode;
  variant: 'success' | 'warning' | 'error' | 'info' | 'pending';
  icon?: React.ReactNode;
  pulse?: boolean;
  className?: string;
}

/**
 * AnimatedBadge - Status badge component with animations
 * 
 * Features:
 * - Icon support
 * - Gradient borders
 * - Color variants (success, warning, error, info, pending)
 * - Pulse animation for pending states
 */
export const AnimatedBadge: React.FC<AnimatedBadgeProps> = ({
  children,
  variant,
  icon,
  pulse = false,
  className = '',
}) => {
  const variantClasses = {
    success: 'badge-premium-success',
    warning: 'badge-premium-warning',
    error: 'badge-premium-error',
    info: 'badge-premium-info',
    pending: 'badge-premium-pending',
  };

  const icons = {
    success: '✓',
    warning: '⚠',
    error: '✕',
    info: 'ℹ',
    pending: '⋯',
  };

  const pulseClass = pulse || variant === 'pending' ? 'animate-pulse-soft' : '';
  const displayIcon = icon || icons[variant];

  return (
    <span className={`${variantClasses[variant]} ${pulseClass} ${className}`}>
      {displayIcon && <span className="text-xs">{displayIcon}</span>}
      {children}
    </span>
  );
};

// Format status text: Remove underscores and convert to title case
const formatStatus = (status: string): string => {
  if (!status) return 'Unknown'
  
  return status
    .replace(/_/g, ' ')  // Replace underscores with spaces
    .split(' ')           // Split into words
    .map(word => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase()) // Title case each word
    .join(' ')            // Join back together
}

// Predefined status badges for common invoice statuses
export const StatusBadge: React.FC<{ status: string; className?: string }> = ({
  status,
  className = '',
}) => {
  const statusConfig: Record<string, { variant: AnimatedBadgeProps['variant']; pulse?: boolean }> = {
    RECEIVED: { variant: 'info' },
    OCR_DONE: { variant: 'info' },
    EXTRACTED: { variant: 'info' },
    PENDING_ACCURACY: { variant: 'warning', pulse: true },
    PENDING_COMPLIANCE: { variant: 'warning', pulse: true },
    PENDING_SENIOR_REVIEW: { variant: 'warning', pulse: true },
    APPROVED: { variant: 'success' },
    REJECTED: { variant: 'error' },
    ESCALATED: { variant: 'warning' }, // Legacy - migrated to PENDING_SENIOR_REVIEW
    pending: { variant: 'pending', pulse: true },
  };

  const upperStatus = status.toUpperCase()
  const config = statusConfig[upperStatus] || statusConfig[status] || {
    variant: 'info' as const,
    pulse: false,
  };

  return (
    <AnimatedBadge variant={config.variant} pulse={config.pulse} className={`${className} whitespace-nowrap`}>
      {formatStatus(status)}
    </AnimatedBadge>
  );
};
