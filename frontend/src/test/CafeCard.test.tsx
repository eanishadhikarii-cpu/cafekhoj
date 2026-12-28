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
    city: 'Birtamode',
    neighbourhood: 'Mukti Chowk',
    category_name: 'Specialty Coffee',
    price_level: 2,
    average_rating: 4.8,
    review_count: 14,
    is_featured: true,
    is_verified: true,
    is_open_now: true,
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
    expect(screen.getByText(/Specialty pour-overs/i)).toBeInTheDocument();
    const links = screen.getAllByRole('link');
    expect(links.some((l) => l.getAttribute('href') === '/cafes/jhapa-espresso-house')).toBe(true);
  });
});
