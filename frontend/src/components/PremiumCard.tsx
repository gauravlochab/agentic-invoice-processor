import React from 'react';

interface PremiumCardProps {
  children: React.ReactNode;
  className?: string;
  variant?: 'default' | 'glass';
  hover?: boolean;
  gradient?: boolean;
  onClick?: () => void;
  style?: React.CSSProperties;
}

/**
 * PremiumCard - Reusable premium card component
 * 
 * Features:
 * - Glassmorphism support
 * - Gradient border option
 * - Hover effects (lift, glow)
 * - Configurable padding and shadows
 */
export const PremiumCard: React.FC<PremiumCardProps> = ({
  children,
  className = '',
  variant = 'default',
  hover = true,
  gradient = false,
  onClick,
  style,
}) => {
  const baseClasses = variant === 'glass' ? 'card-premium-glass' : 'card-premium';
  const hoverClasses = hover ? '' : 'hover:shadow-elevation-2 hover:-translate-y-0';
  const gradientClasses = gradient
    ? 'relative before:absolute before:inset-0 before:rounded-xl before:p-[1px] before:bg-gradient-to-br before:from-primary-400 before:to-primary-600 before:-z-10'
    : '';
  const clickableClasses = onClick ? 'cursor-pointer' : '';

  return (
    <div
      className={`${baseClasses} ${hoverClasses} ${gradientClasses} ${clickableClasses} ${className}`}
      onClick={onClick}
      style={style}
    >
      {children}
    </div>
  );
};
