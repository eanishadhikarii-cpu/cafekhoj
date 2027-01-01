import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { SearchModal } from '../components/common/SearchModal';
import { FilterDrawer } from '../components/common/FilterDrawer';
import { EmptyState } from '../components/common/EmptyState';
import { SkeletonLoader } from '../components/common/SkeletonLoader';
import { Navbar } from '../components/common/Navbar';
import { ExplorePage } from '../pages/ExplorePage';

const mockGlobalSearch = vi.fn();
const mockGetCafes = vi.fn();
const mockGetCategories = vi.fn();
const mockGetFacilities = vi.fn();

vi.mock('../services/api', () => ({
  api: {
    globalSearch: (...args: any[]) => mockGlobalSearch(...args),
    getCafes: (...args: any[]) => mockGetCafes(...args),
    getCategories: (...args: any[]) => mockGetCategories(...args),
    getFacilities: (...args: any[]) => mockGetFacilities(...args),
    toggleFavourite: vi.fn(),
  },
}));

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({
    user: null,
    token: null,
    isLoading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    updateUser: vi.fn(),
    isAdmin: false,
    isBusiness: false,
  }),
}));

vi.mock('../context/LocationContext', () => ({
  useLocation: () => ({
    selectedCity: 'Birtamode',
    setSelectedCity: vi.fn(),
    locations: [{ id: 1, city: 'Birtamode' }, { id: 2, city: 'Damak' }],
    userCoords: null,
    geoPermission: 'prompt',
    requestUserLocation: vi.fn().mockResolvedValue(null),
    isLocating: false,
  }),
}));

describe('SearchModal', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('shows popular and recent searches, clears history, and closes on Escape', () => {
    localStorage.setItem('cafekhoj_recent_searches', JSON.stringify(['Chiya Ghar']));
    const onClose = vi.fn();

    render(
      <MemoryRouter>
        <SearchModal isOpen={true} onClose={onClose} />
      </MemoryRouter>
    );

    expect(screen.getByText('Recent Searches')).toBeInTheDocument();
    expect(screen.getByText('Chiya Ghar')).toBeInTheDocument();
    expect(screen.getByText('Popular Searches')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Clear History'));
    expect(screen.queryByText('Chiya Ghar')).not.toBeInTheDocument();

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalled();
  });

  it('displays search suggestions, clear-search button, and empty state', async () => {
    mockGlobalSearch.mockResolvedValueOnce({ cafes: [], categories: [], locations: [] });
    render(
      <MemoryRouter>
        <SearchModal isOpen={true} onClose={vi.fn()} />
      </MemoryRouter>
    );

    const input = screen.getByLabelText(/search cafes, restaurants/i) as HTMLInputElement;
    fireEvent.change(input, { target: { value: 'NoMatchXYZ' } });

    await waitFor(() => {
      expect(screen.getByText('No places found.')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /clear search/i }));
    expect(input.value).toBe('');
  });
});

describe('FilterDrawer, SkeletonLoader, EmptyState & Navbar', () => {
  it('FilterDrawer handles Clear All, Apply, and Escape key', () => {
    const onClose = vi.fn();
    const onClearAll = vi.fn();

    render(
      <FilterDrawer isOpen={true} onClose={onClose} onClearAll={onClearAll} resultCount={12}>
        <div>Filter Controls</div>
      </FilterDrawer>
    );

    expect(screen.getByText('Show 12 Places')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Clear All'));
    expect(onClearAll).toHaveBeenCalled();

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalled();
  });

  it('renders SkeletonLoader with status role and EmptyState action', () => {
    const onAction = vi.fn();
    render(
      <>
        <SkeletonLoader count={2} />
        <EmptyState title="Nothing here" description="Try again" actionLabel="Reset" onAction={onAction} />
      </>
    );

    expect(screen.getByRole('status', { name: /loading businesses/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Reset' }));
    expect(onAction).toHaveBeenCalled();
  });

  it('Navbar opens and closes mobile navigation drawer', () => {
    render(
      <MemoryRouter>
        <Navbar onOpenSearch={vi.fn()} />
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole('button', { name: /open menu/i }));
    expect(screen.getByRole('dialog', { name: /mobile navigation/i })).toBeInTheDocument();

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByRole('dialog', { name: /mobile navigation/i })).not.toBeInTheDocument();
  });

  it('ExplorePage sorts results by Price: Low to High', async () => {
    mockGetCategories.mockResolvedValue([]);
    mockGetFacilities.mockResolvedValue([]);
    mockGetCafes.mockResolvedValue({
      results: [
        {
          id: 1,
          name: 'Premium Lounge',
          slug: 'premium-lounge',
          description: 'Upscale',
          address: 'Birtamode',
          location: { id: 1, country: 'Nepal', province: 'Koshi', district: 'Jhapa', city: 'Birtamode' },
          latitude: '26.64',
          longitude: '87.98',
          price_range: 'premium',
          verification_status: 'verified',
          publication_status: 'published',
          average_rating: 4.5,
          review_count: 5,
          is_sample_data: false,
          categories: [],
          facilities: [],
          created_at: '2026-12-01T00:00:00Z',
        },
        {
          id: 2,
          name: 'Budget Chiya',
          slug: 'budget-chiya',
          description: 'Affordable',
          address: 'Damak',
          location: { id: 2, country: 'Nepal', province: 'Koshi', district: 'Jhapa', city: 'Damak' },
          latitude: '26.66',
          longitude: '87.69',
          price_range: 'budget',
          verification_status: 'unverified',
          publication_status: 'published',
          average_rating: 4.2,
          review_count: 3,
          is_sample_data: false,
          categories: [],
          facilities: [],
          created_at: '2026-12-01T00:00:00Z',
        },
      ],
    });

    render(
      <MemoryRouter>
        <ExplorePage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Premium Lounge')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/sort results/i), { target: { value: 'price_asc' } });

    await waitFor(() => {
      const headings = screen.getAllByRole('heading', { level: 3 });
      expect(headings[0]).toHaveTextContent('Budget Chiya');
      expect(headings[1]).toHaveTextContent('Premium Lounge');
    });
  });
});
