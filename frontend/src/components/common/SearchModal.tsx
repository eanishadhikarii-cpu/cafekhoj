import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, X, MapPin, Coffee, Clock, ArrowRight, Loader2 } from 'lucide-react';
import { api } from '../../services/api';
import { Cafe, Category } from '../../types';
import styles from './SearchModal.module.css';

interface SearchModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const RECENT_STORAGE_KEY = 'cafekhoj_recent_searches';
const POPULAR_SEARCHES = ['Birtamode', 'Damak', 'Coffee', 'Bakery', 'Chiya', 'Study Wi-Fi'];

function readRecentSearches(): string[] {
  try {
    const raw = localStorage.getItem(RECENT_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.slice(0, 5) : [];
  } catch {
    return [];
  }
}

function saveRecentSearch(term: string) {
  const clean = term.trim();
  if (!clean) return;
  const next = [clean, ...readRecentSearches().filter((t) => t.toLowerCase() !== clean.toLowerCase())].slice(0, 5);
  try {
    localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage quota errors.
  }
}

export const SearchModal: React.FC<SearchModalProps> = ({ isOpen, onClose }) => {
  const [query, setQuery] = useState('');
  const [recentSearches, setRecentSearches] = useState<string[]>([]);
  const [results, setResults] = useState<{
    cafes: Cafe[];
    categories: Category[];
    locations: { id: number; name: string; city: string }[];
  }>({ cafes: [], categories: [], locations: [] });
  const [isLoading, setIsLoading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (isOpen) {
      setRecentSearches(readRecentSearches());
      setTimeout(() => inputRef.current?.focus(), 60);
    } else {
      setQuery('');
      setResults({ cafes: [], categories: [], locations: [] });
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!query.trim() || query.trim().length < 2) {
      setResults({ cafes: [], categories: [], locations: [] });
      return;
    }

    const timer = setTimeout(async () => {
      try {
        setIsLoading(true);
        const data = await api.globalSearch(query.trim());
        setResults({
          cafes: data.cafes || [],
          categories: data.categories || [],
          locations: data.locations || [],
        });
      } catch (err) {
        console.error('Search error:', err);
      } finally {
        setIsLoading(false);
      }
    }, 220);

    return () => clearTimeout(timer);
  }, [query]);

  if (!isOpen) return null;

  const submitQuery = (q: string) => {
    const clean = q.trim();
    if (!clean) return;
    saveRecentSearch(clean);
    onClose();
    navigate(`/explore?search=${encodeURIComponent(clean)}`);
  };

  const hasResults =
    results.cafes.length > 0 || results.categories.length > 0 || results.locations.length > 0;

  return (
    <div
      className={styles.backdrop}
      role="dialog"
      aria-modal="true"
      aria-label="Search CafeKhoj"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className={styles.dialog}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuery(query);
          }}
          className={styles.form}
        >
          <Search size={18} color="var(--ck-primary)" aria-hidden="true" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search cafes, restaurants, food or locations..."
            aria-label="Search cafes, restaurants, food or locations"
            className={styles.input}
          />
          {isLoading && <Loader2 size={16} color="var(--ck-primary)" aria-hidden="true" />}
          {query && (
            <button
              type="button"
              onClick={() => setQuery('')}
              aria-label="Clear search"
              className={`${styles.iconBtn} ck-focus-ring`}
            >
              <X size={16} />
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            aria-label="Close search"
            className={`${styles.iconBtn} ck-focus-ring`}
          >
            <X size={18} />
          </button>
        </form>

        <div className={styles.body}>
          {query.trim().length < 2 ? (
            <>
              {recentSearches.length > 0 && (
                <div>
                  <div className={styles.sectionHeader}>
                    <h3 className={styles.sectionTitle}>Recent Searches</h3>
                    <button
                      type="button"
                      onClick={() => {
                        localStorage.removeItem(RECENT_STORAGE_KEY);
                        setRecentSearches([]);
                      }}
                      className={styles.clearTextBtn}
                    >
                      Clear History
                    </button>
                  </div>
                  <div className={styles.chips}>
                    {recentSearches.map((term) => (
                      <button
                        key={term}
                        type="button"
                        onClick={() => submitQuery(term)}
                        className={`${styles.chip} ck-focus-ring`}
                      >
                        <Clock size={13} aria-hidden="true" />
                        <span>{term}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div>
                <div className={styles.sectionHeader}>
                  <h3 className={styles.sectionTitle}>Popular Searches</h3>
                </div>
                <div className={styles.chips}>
                  {POPULAR_SEARCHES.map((term) => (
                    <button
                      key={term}
                      type="button"
                      onClick={() => submitQuery(term)}
                      className={`${styles.chip} ck-focus-ring`}
                    >
                      <Search size={13} aria-hidden="true" />
                      <span>{term}</span>
                    </button>
                  ))}
                </div>
              </div>
            </>
          ) : !isLoading && !hasResults ? (
            <div className={styles.emptyBox}>
              <h3 className={styles.emptyTitle}>No places found.</h3>
              <p className={styles.emptySub}>Try another search or explore a different category.</p>
            </div>
          ) : (
            <>
              {results.cafes.length > 0 && (
                <div>
                  <div className={styles.sectionHeader}>
                    <h3 className={styles.sectionTitle}>Places</h3>
                  </div>
                  <div className={styles.resultList}>
                    {results.cafes.map((cafe) => (
                      <button
                        key={cafe.id}
                        type="button"
                        onClick={() => {
                          saveRecentSearch(cafe.name);
                          onClose();
                          navigate(`/cafes/${cafe.slug}`);
                        }}
                        className={`${styles.resultItem} ck-focus-ring`}
                      >
                        <div>
                          <span className={styles.resultName}>{cafe.name}</span>
                          <span className={styles.resultMeta}>
                            {cafe.address}, {cafe.location?.city}
                          </span>
                        </div>
                        <ArrowRight size={15} color="var(--ck-primary)" aria-hidden="true" />
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {results.categories.length > 0 && (
                <div>
                  <div className={styles.sectionHeader}>
                    <h3 className={styles.sectionTitle}>Categories</h3>
                  </div>
                  <div className={styles.chips}>
                    {results.categories.map((cat) => (
                      <button
                        key={cat.id}
                        type="button"
                        onClick={() => {
                          onClose();
                          navigate(`/categories/${cat.slug}`);
                        }}
                        className={`${styles.chip} ck-focus-ring`}
                      >
                        <Coffee size={13} aria-hidden="true" />
                        <span>{cat.name}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {results.locations.length > 0 && (
                <div>
                  <div className={styles.sectionHeader}>
                    <h3 className={styles.sectionTitle}>Locations</h3>
                  </div>
                  <div className={styles.chips}>
                    {results.locations.map((loc) => (
                      <button
                        key={loc.id}
                        type="button"
                        onClick={() => {
                          onClose();
                          navigate(`/explore?city=${encodeURIComponent(loc.city)}`);
                        }}
                        className={`${styles.chip} ck-focus-ring`}
                      >
                        <MapPin size={13} aria-hidden="true" />
                        <span>{loc.city}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
