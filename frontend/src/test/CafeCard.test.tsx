import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { CafeCard } from '../components/common/CafeCard';
import { Cafe } from '../types';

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

describe('CafeCard', () => {
  const sampleCafe: Cafe = {
    id: 1,
    cafe_code: 'CK-000001',
    name: 'Jhapa Espresso House',
    slug: 'jhapa-espresso-house',
    tagline: 'Specialty pour-overs',
    description: 'Cozy workspace in Birtamode.',
    address: 'Mukti Chowk, Birtamode',
    location: {
      id: 1,
      country: 'Nepal',
      province: 'Koshi Province',
      district: 'Jhapa',
      city: 'Birtamode',
      neighbourhood: 'Mukti Chowk',
    },
    latitude: '26.643800',
    longitude: '87.989600',
    price_range: 'moderate',
    verification_status: 'verified',
    publication_status: 'published',
    average_rating: 4.8,
    review_count: 14,
    is_sample_data: false,
    categories: [{ id: 1, name: 'Specialty Coffee', slug: 'specialty-coffee', icon_name: 'coffee' }],
    facilities: [],
    created_at: '2026-12-01T00:00:00Z',
  };

  it('renders cafe name, location, and detail link', () => {
    render(
      <MemoryRouter>
        <CafeCard cafe={sampleCafe} />
      </MemoryRouter>
    );

    expect(screen.getByText('Jhapa Espresso House')).toBeInTheDocument();
    expect(screen.getByText('4.8')).toBeInTheDocument();
    expect(screen.getByText(/NPR 250 - 600/i)).toBeInTheDocument();
    expect(screen.getByText(/Specialty Coffee/i)).toBeInTheDocument();
    expect(screen.getByText('Verified')).toBeInTheDocument();
    const links = screen.getAllByRole('link');
    expect(links.some((l) => l.getAttribute('href') === '/cafes/jhapa-espresso-house')).toBe(true);
  });

  it('renders Claimed and Unverified directory badges accurately', () => {
    const claimedCafe: Cafe = { ...sampleCafe, listing_status: 'CLAIMED', verification_status: 'unverified' };
    const { rerender } = render(
      <MemoryRouter>
        <CafeCard cafe={claimedCafe} />
      </MemoryRouter>
    );
    expect(screen.getByText('Claimed')).toBeInTheDocument();

    const unverifiedCafe: Cafe = { ...sampleCafe, listing_status: 'UNVERIFIED', verification_status: 'unverified' };
    rerender(
      <MemoryRouter>
        <CafeCard cafe={unverifiedCafe} />
      </MemoryRouter>
    );
    expect(screen.getByText('Unverified')).toBeInTheDocument();
  });
});
