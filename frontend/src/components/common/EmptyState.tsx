import React from 'react';
import { Coffee } from 'lucide-react';
import styles from './EmptyState.module.css';

interface EmptyStateProps {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  description,
  actionLabel,
  onAction,
}) => {
  return (
    <div className={styles.box} role="status">
      <div className={styles.iconWrap} aria-hidden="true">
        <Coffee size={24} />
      </div>
      <h3 className={styles.title}>{title}</h3>
      <p className={styles.description}>{description}</p>
      {actionLabel && onAction && (
        <button type="button" onClick={onAction} className={`${styles.actionBtn} ck-focus-ring`}>
          {actionLabel}
        </button>
      )}
    </div>
  );
};
