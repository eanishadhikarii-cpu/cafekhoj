import React from 'react';
import styles from './SkeletonLoader.module.css';

interface SkeletonLoaderProps {
  count?: number;
}

export const SkeletonLoader: React.FC<SkeletonLoaderProps> = ({ count = 4 }) => {
  return (
    <div className={styles.grid} role="status" aria-busy="true" aria-label="Loading businesses">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className={styles.card}>
          <div className={styles.image} />
          <div className={styles.body}>
            <div className={`${styles.line} ${styles.lineShort}`} />
            <div className={styles.line} />
            <div className={`${styles.line} ${styles.lineShort}`} />
          </div>
        </div>
      ))}
    </div>
  );
};
