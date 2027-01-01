import React, { useEffect } from 'react';
import { X } from 'lucide-react';
import styles from './FilterDrawer.module.css';

interface FilterDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  onClearAll: () => void;
  resultCount: number;
  children: React.ReactNode;
}

export const FilterDrawer: React.FC<FilterDrawerProps> = ({
  isOpen,
  onClose,
  onClearAll,
  resultCount,
  children,
}) => {
  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className={styles.backdrop}
      role="dialog"
      aria-modal="true"
      aria-label="Filter places"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className={styles.drawer}>
        <div className={styles.header}>
          <h2 className={styles.title}>Filter Places</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close filters"
            className={`${styles.closeBtn} ck-focus-ring`}
          >
            <X size={20} />
          </button>
        </div>
        <div className={styles.body}>{children}</div>
        <div className={styles.footer}>
          <button type="button" onClick={onClearAll} className={`${styles.clearBtn} ck-focus-ring`}>
            Clear All
          </button>
          <button type="button" onClick={onClose} className={`${styles.applyBtn} ck-focus-ring`}>
            Show {resultCount} Places
          </button>
        </div>
      </div>
    </div>
  );
};
