import React from 'react';
import { CheckCircle2, AlertCircle, Sparkles, Tag, ShieldCheck, Info } from 'lucide-react';
import styles from './Badge.module.css';

interface BadgeProps {
  type: 'verified' | 'claimed' | 'unverified' | 'sample' | 'sponsored' | 'price' | 'status';
  text?: string;
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({ type, text, className = '' }) => {
  if (type === 'verified') {
    return (
      <span
        title="Verified: business details and address confirmed by CafeKhoj administrators."
        className={`${styles.badge} ${styles.verified} ${className}`}
      >
        <CheckCircle2 size={13} aria-hidden="true" />
        <span>Verified</span>
      </span>
    );
  }

  if (type === 'claimed') {
    return (
      <span
        title="Claimed: ownership approved for this business; pending full verification."
        className={`${styles.badge} ${styles.claimed} ${className}`}
      >
        <ShieldCheck size={13} aria-hidden="true" />
        <span>Claimed</span>
      </span>
    );
  }

  if (type === 'unverified') {
    return (
      <span
        title="Unverified: discovered in directory; details not yet confirmed by an administrator."
        className={`${styles.badge} ${styles.unverified} ${className}`}
      >
        <Info size={12} aria-hidden="true" />
        <span>Unverified</span>
      </span>
    );
  }

  if (type === 'sample') {
    return (
      <span
        title="Sample demo record - not genuine customer feedback"
        className={`${styles.badge} ${styles.sample} ${className}`}
      >
        <AlertCircle size={12} aria-hidden="true" />
        <span>Sample Data</span>
      </span>
    );
  }

  if (type === 'sponsored') {
    return (
      <span className={`${styles.badge} ${styles.sponsored} ${className}`}>
        <Sparkles size={13} aria-hidden="true" />
        <span>Sponsored</span>
      </span>
    );
  }

  if (type === 'price') {
    const labels: Record<string, string> = {
      budget: 'Budget · < NPR 250',
      moderate: 'NPR 250 - 600',
      premium: 'Premium · NPR 600+',
    };
    return (
      <span className={`${styles.badge} ${styles.price} ${className}`}>
        <Tag size={12} aria-hidden="true" />
        <span>{labels[text || 'moderate'] || text}</span>
      </span>
    );
  }

  return <span className={`${styles.badge} ${styles.status} ${className}`}>{text}</span>;
};
